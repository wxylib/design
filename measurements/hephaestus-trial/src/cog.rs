//! Minimal COG reader for the GHRSST MUR COGs: IFDs (base + overviews),
//! tile offsets and sizes, ZSTD + horizontal predictor int16 decode.
//! One range GET for the header, one per tile; both cached on disk.

use std::collections::HashMap;
use std::path::PathBuf;
use std::sync::Mutex;

const HEAD: u64 = 1 << 17;

#[derive(Clone, Debug)]
pub struct Ifd {
    pub width: usize,
    pub height: usize,
    pub tw: usize,
    pub th: usize,
    pub offsets: Vec<u64>,
    pub sizes: Vec<u64>,
    pub predictor: u16,
}

impl Ifd {
    pub fn ncol(&self) -> usize {
        self.width.div_ceil(self.tw)
    }
}

pub struct Http {
    agent: ureq::Agent,
    cache: PathBuf,
    pub fetched: Mutex<u64>,
    pub requests: Mutex<u64>,
}

impl Http {
    pub fn new(cache: PathBuf) -> Self {
        std::fs::create_dir_all(&cache).unwrap();
        let agent = ureq::AgentBuilder::new()
            .timeout(std::time::Duration::from_secs(120))
            .try_proxy_from_env(true)
            .build();
        Http { agent, cache, fetched: Mutex::new(0), requests: Mutex::new(0) }
    }

    fn key(url: &str, start: u64, size: u64) -> String {
        let name = url.rsplit('/').next().unwrap_or("x");
        format!("{name}.{start}.{size}")
    }

    /// Range GET with a disk cache. Returns (bytes, came from network).
    pub fn get(&self, url: &str, start: u64, size: u64) -> (Vec<u8>, bool) {
        let path = self.cache.join(Self::key(url, start, size));
        if let Ok(b) = std::fs::read(&path) {
            return (b, false);
        }
        let range = format!("bytes={}-{}", start, start + size - 1);
        let mut last = None;
        for _ in 0..8 {
            match self.agent.get(url).set("Range", &range).call() {
                Ok(r) => {
                    let mut buf = Vec::with_capacity(size as usize);
                    if let Err(e) = std::io::Read::read_to_end(&mut r.into_reader(), &mut buf) {
                        eprintln!("retry {url}: {e}");
                        std::thread::sleep(std::time::Duration::from_millis(500));
                        continue;
                    }
                    *self.fetched.lock().unwrap() += buf.len() as u64;
                    *self.requests.lock().unwrap() += 1;
                    std::fs::write(&path, &buf).ok();
                    return (buf, true);
                }
                Err(e) => {
                    last = Some(e);
                    std::thread::sleep(std::time::Duration::from_millis(500));
                }
            }
        }
        panic!("GET {url} {range}: {last:?} (or read errors)");
    }
}

pub struct Cog {
    pub url: String,
    pub ifds: Vec<Ifd>,
}

fn rd<const N: usize>(b: &[u8], at: usize) -> [u8; N] {
    b[at..at + N].try_into().unwrap()
}

impl Cog {
    pub fn open(http: &Http, url: &str) -> Cog {
        let (buf, _) = http.get(url, 0, HEAD);
        assert_eq!(&buf[..2], b"II", "little-endian TIFF expected");
        let big = u16::from_le_bytes(rd(&buf, 2)) == 43;
        let mut off = if big { u64::from_le_bytes(rd(&buf, 8)) } else { u32::from_le_bytes(rd(&buf, 4)) as u64 };
        let bytes = |start: u64, size: u64| -> Vec<u8> {
            if start + size <= buf.len() as u64 {
                buf[start as usize..(start + size) as usize].to_vec()
            } else {
                http.get(url, start, size).0
            }
        };
        let mut ifds = Vec::new();
        while off != 0 {
            let n = if big { u64::from_le_bytes(rd(&bytes(off, 8), 0)) } else { u16::from_le_bytes(rd(&bytes(off, 2), 0)) as u64 } as usize;
            let ent = if big { 20 } else { 12 };
            let base = off + if big { 8 } else { 2 };
            let raw = bytes(base, (n * ent + if big { 8 } else { 4 }) as u64);
            let mut tags: HashMap<u16, Vec<u64>> = HashMap::new();
            for i in 0..n {
                let r = &raw[i * ent..(i + 1) * ent];
                let tag = u16::from_le_bytes(rd(r, 0));
                let typ = u16::from_le_bytes(rd(r, 2));
                let cnt = if big { u64::from_le_bytes(rd(r, 4)) } else { u32::from_le_bytes(rd(r, 4)) as u64 } as usize;
                let vr = if big { &r[12..20] } else { &r[8..12] };
                let sz = match typ { 3 => 2, 4 => 4, 16 => 8, 1 | 2 | 7 => 1, 11 => 4, 12 => 8, _ => 1 };
                let nbytes = sz * cnt;
                let data = if nbytes > vr.len() {
                    let voff = if big { u64::from_le_bytes(rd(vr, 0)) } else { u32::from_le_bytes(rd(vr, 0)) as u64 };
                    if matches!(tag, 254 | 256 | 257 | 259 | 317 | 322 | 323 | 324 | 325) { bytes(voff, nbytes as u64) } else { continue }
                } else {
                    vr[..nbytes].to_vec()
                };
                let vals: Vec<u64> = match typ {
                    3 => data.chunks(2).map(|c| u16::from_le_bytes([c[0], c[1]]) as u64).collect(),
                    4 => data.chunks(4).map(|c| u32::from_le_bytes(c.try_into().unwrap()) as u64).collect(),
                    16 => data.chunks(8).map(|c| u64::from_le_bytes(c.try_into().unwrap())).collect(),
                    _ => continue,
                };
                tags.insert(tag, vals);
            }
            let nxt = &raw[n * ent..];
            off = if big { u64::from_le_bytes(rd(nxt, 0)) } else { u32::from_le_bytes(rd(nxt, 0)) as u64 };
            if tags.get(&254).map(|v| v[0] & 4 != 0).unwrap_or(false) {
                continue; // mask IFD
            }
            let g = |t: u16| tags.get(&t).map(|v| v[0]).unwrap_or(0) as usize;
            ifds.push(Ifd {
                width: g(256),
                height: g(257),
                tw: g(322),
                th: g(323),
                offsets: tags.remove(&324).unwrap_or_default(),
                sizes: tags.remove(&325).unwrap_or_default(),
                predictor: tags.get(&317).map(|v| v[0] as u16).unwrap_or(1),
            });
        }
        Cog { url: url.to_string(), ifds }
    }

    /// Decode one tile to int16 (th x tw, row-major). Returns (values, bytes, from network).
    pub fn tile(&self, http: &Http, k: usize, col: usize, row: usize) -> (Vec<i16>, u64, bool) {
        let lv = &self.ifds[k];
        let i = row * lv.ncol() + col;
        let (off, size) = (lv.offsets[i], lv.sizes[i]);
        let (raw, net) = http.get(&self.url, off, size);
        let dec = zstd::bulk::decompress(&raw, lv.tw * lv.th * 2).expect("zstd");
        let mut a: Vec<i16> = dec.chunks(2).map(|c| i16::from_le_bytes([c[0], c[1]])).collect();
        if lv.predictor == 2 {
            for r in 0..lv.th {
                let row = &mut a[r * lv.tw..(r + 1) * lv.tw];
                for x in 1..row.len() {
                    row[x] = row[x].wrapping_add(row[x - 1]);
                }
            }
        }
        (a, size, net)
    }
}
