//! Throwaway trial: hephaestus linked plots over GHRSST MUR.
//!
//! A map (lon x lat, one day) and a Hovmoller (lon x time at one latitude)
//! share the scale "lon". The Hovmoller's time axis is the scale "day",
//! and the map shows the day at the centre of that scale, so the map
//! follows the Hovmoller in time too. Each step of a scripted interaction
//! changes one scale with `PlotComposition::update_scale`, as a pan or
//! zoom on either panel would; a listener then reads the new domains,
//! plans the reads (rwarp::view for the map, a per-axis rule for the
//! Hovmoller), fetches only the chunks not already held, redraws each
//! panel's image from the plan, and renders a frame.
//!
//! The day list comes from the published GHRSST mdim VRT; the reads go to
//! each day's COG at the overview level the plan picks.
//!
//! usage: hovlink OUT_DIR   (HOVLINK_CACHE: range cache dir, default ./cache;
//! SOURCE_COOP_MIRROR: replaces https://data.source.coop/ in URLs)

mod cog;

use std::collections::{BTreeMap, BTreeSet, HashMap};
use std::sync::{Arc, Mutex};
use std::time::Instant;

use cog::{Cog, Http};
use hephaestus::backend::svg::{write_svg_to, SvgConfig, SvgScene};
use hephaestus::color::{rgb8, Color};
use hephaestus::composition::{stack, Composition, Patch};
use hephaestus::geometry::Size;
use hephaestus::image::PngCompression;
use hephaestus::plot::chrome::axis::{Axis, AxisPlacement};
use hephaestus::plot::{scale, ImageGeom, ImageRegistry, Plot, PlotComposition, SegmentGeom};
use hephaestus::scales::chrome::AxisSide;
use hephaestus::scales::value::Date;
use hephaestus::scales::InputRange;
use rayon::prelude::*;
use rwarp::view::{plan_view, Level, Need, Source, View, ViewOptions};
use rwarp::CrsTransform;
use serde_json::json;

const VRT: &str = "https://data.source.coop/ausantarctic/ghrsst-mur-v2/ghrsst-mur-v2.vrt";
const LAT: f64 = -42.0;
const LEFT: f64 = -179.995;
const TOP: f64 = 89.995;
const BASE_DX: f64 = 0.01;
const W: u32 = 1100;
const H: u32 = 1000;
const DPI: f64 = 96.0;

struct Same;
impl CrsTransform for Same {
    fn convert(&self, x: f64, y: f64) -> Option<(f64, f64)> {
        Some((x, y))
    }
}

fn mirror(url: &str) -> String {
    match std::env::var("SOURCE_COOP_MIRROR") {
        Ok(m) => url.replace("https://data.source.coop/", &m),
        Err(_) => url.to_string(),
    }
}

/// Day (days since 1970-01-01) -> COG URL, from the mdim VRT's
/// analysed_sst sources. Dates are read from the file names.
fn day_index(http: &Http) -> BTreeMap<i32, String> {
    let head = http.agent_get_whole(&mirror(VRT));
    let text = String::from_utf8(head).unwrap();
    let mut out = BTreeMap::new();
    for part in text.split("<SourceFilename").skip(1) {
        let s = &part[part.find('>').unwrap() + 1..part.find("</SourceFilename>").unwrap()];
        if !s.ends_with("_analysed_sst.tif") {
            continue;
        }
        let url = s.trim_start_matches("/vsicurl/");
        let name = url.rsplit('/').next().unwrap();
        let (y, m, d) = (name[0..4].parse().unwrap(), name[4..6].parse().unwrap(), name[6..8].parse().unwrap());
        out.insert(Date::from_ymd(y, m, d).to_days(), mirror(url));
    }
    out
}

trait Whole {
    fn agent_get_whole(&self, url: &str) -> Vec<u8>;
}
impl Whole for Http {
    fn agent_get_whole(&self, url: &str) -> Vec<u8> {
        let dir = std::env::var("HOVLINK_CACHE").unwrap_or_else(|_| "cache".into());
        std::fs::create_dir_all(&dir).ok();
        let path = std::path::Path::new(&dir).join("ghrsst-mur-v2.vrt");
        let path = path.as_path();
        if let Ok(b) = std::fs::read(path) {
            return b;
        }
        let r = ureq::AgentBuilder::new().try_proxy_from_env(true).build().get(url).call().unwrap();
        let mut buf = Vec::new();
        std::io::Read::read_to_end(&mut r.into_reader(), &mut buf).unwrap();
        std::fs::write(path, &buf).ok();
        buf
    }
}

/// Level k geotransform from the COG IFD sizes.
fn gt(width: usize, height: usize) -> [f64; 6] {
    let dx = BASE_DX * 36000.0 / width as f64;
    let dy = BASE_DX * 17999.0 / height as f64;
    [LEFT, dx, 0.0, TOP, 0.0, -dy]
}

fn colour(v: i16) -> [u8; 4] {
    if v == -32768 {
        return [214, 214, 206, 255];
    }
    let c = v as f64 * 0.001 + 25.0; // deg C
    let t = ((c + 2.0) / 32.0).clamp(0.0, 1.0);
    // A blue-to-yellow ramp through teal (viridis-like stops).
    let stops: [[f64; 3]; 5] = [[68.0, 1.0, 84.0], [59.0, 82.0, 139.0], [33.0, 145.0, 140.0], [94.0, 201.0, 98.0], [253.0, 231.0, 37.0]];
    let x = t * 4.0;
    let i = (x.floor() as usize).min(3);
    let f = x - i as f64;
    let l = |a: f64, b: f64| (a + (b - a) * f) as u8;
    [l(stops[i][0], stops[i + 1][0]), l(stops[i][1], stops[i + 1][1]), l(stops[i][2], stops[i + 1][2]), 255]
}

fn image(w: usize, h: usize, px: Vec<u8>) -> hephaestus::brush::Image {
    let bytes = hephaestus::image::encode_png(w as u32, h as u32, &px, PngCompression::Fast, None).unwrap();
    hephaestus::image::decode_png(&bytes).unwrap()
}

fn domain(view: &PlotComposition, name: &str) -> (f64, f64) {
    match view.scale(name).and_then(|s| s.input_range()) {
        Some(InputRange::Continuous { min, max }) => (*min, *max),
        other => panic!("scale {name}: {other:?}"),
    }
}

struct Store {
    http: Http,
    days: BTreeMap<i32, String>,
    cogs: Mutex<HashMap<i32, Arc<Cog>>>,
    map_tiles: Mutex<HashMap<(i32, usize, usize, usize), Arc<Vec<i16>>>>,
    hov_rows: Mutex<HashMap<(i32, usize, usize), Arc<Vec<i16>>>>,
}

#[derive(Default)]
struct Cost {
    planned: usize,
    held: usize,
    fetched: usize,
    bytes: u64,
}

impl Store {
    fn cog(&self, day: i32) -> Arc<Cog> {
        if let Some(c) = self.cogs.lock().unwrap().get(&day) {
            return c.clone();
        }
        let c = Arc::new(Cog::open(&self.http, &self.days[&day]));
        self.cogs.lock().unwrap().insert(day, c.clone());
        c
    }

    fn source(&self, day: i32) -> (Source, Vec<cog::Ifd>) {
        let c = self.cog(day);
        let levels = c.ifds.iter().map(|l| Level::new(gt(l.width, l.height), [l.width, l.height], [l.tw, l.th])).collect();
        (Source::geographic(levels), c.ifds.clone())
    }
}

/// Map: plan with rwarp::view, fetch, draw each screen pixel from the
/// finest planned chunk that holds it.
fn map_frame(store: &Store, day: i32, ext: [f64; 4], px: [usize; 2]) -> (Vec<u8>, Cost, serde_json::Value) {
    let (source, ifds) = store.source(day);
    let view = View::new(ext, px);
    let plan = plan_view(&view, &source, &Same, Some(&Same), &ViewOptions::default().with_need(Need::Area).with_drop_covered(false));
    let keys: BTreeSet<(usize, usize, usize)> = plan.keys().map(|k| (k.level, k.col, k.row)).collect();
    let mut cost = Cost { planned: keys.len(), ..Default::default() };
    let missing: Vec<_> = {
        let held = store.map_tiles.lock().unwrap();
        keys.iter().filter(|&&(k, c, r)| !held.contains_key(&(day, k, c, r))).cloned().collect()
    };
    cost.held = keys.len() - missing.len();
    let cogh = store.cog(day);
    let got: Vec<_> = missing.par_iter().map(|&(k, c, r)| {
        let (a, n, net) = cogh.tile(&store.http, k, c, r);
        ((k, c, r), a, n, net)
    }).collect();
    for (key, a, n, net) in got {
        cost.fetched += 1;
        if net {
            cost.bytes += n;
        }
        store.map_tiles.lock().unwrap().insert((day, key.0, key.1, key.2), Arc::new(a));
    }
    let tiles = store.map_tiles.lock().unwrap();
    let mut levels: Vec<usize> = keys.iter().map(|k| k.0).collect::<BTreeSet<_>>().into_iter().collect();
    levels.sort();
    let mut out = vec![0u8; px[0] * px[1] * 4];
    for y in 0..px[1] {
        for x in 0..px[0] {
            let (lon, lat) = view.at(x as f64 + 0.5, y as f64 + 0.5);
            let mut rgba = [255, 255, 255, 0];
            for &k in &levels {
                let l = &ifds[k];
                let g = gt(l.width, l.height);
                let (ci, ri) = (((lon - g[0]) / g[1]).floor(), ((lat - g[3]) / g[5]).floor());
                if ci < 0.0 || ri < 0.0 || ci as usize >= l.width || ri as usize >= l.height {
                    continue;
                }
                let (ci, ri) = (ci as usize, ri as usize);
                let (c, r) = (ci / l.tw, ri / l.th);
                if !keys.contains(&(k, c, r)) {
                    continue;
                }
                if let Some(t) = tiles.get(&(day, k, c, r)) {
                    rgba = colour(t[(ri % l.th) * l.tw + ci % l.tw]);
                    break;
                }
            }
            out[(y * px[0] + x) * 4..][..4].copy_from_slice(&rgba);
        }
    }
    let per_level: BTreeMap<usize, usize> = keys.iter().fold(BTreeMap::new(), |mut m, k| {
        *m.entry(k.0).or_insert(0) += 1;
        m
    });
    (out, cost, json!({"levels": per_level}))
}

/// Hovmoller: per-axis rule. The level comes from lon per pixel (the axis
/// that has overviews); time has none, so it gets a nearest-neighbour
/// stride. One tile per (day, level, lon column), of which one row is kept.
fn hov_frame(store: &Store, lon: (f64, f64), days: (f64, f64), px: [usize; 2]) -> (Vec<u8>, Cost, serde_json::Value) {
    let first = *store.days.keys().next().unwrap();
    let (_, ifds) = store.source(first.max(days.0 as i32));
    let px_lon = (lon.1 - lon.0) / px[0] as f64;
    let px_day = (days.1 - days.0) / px[1] as f64;
    let level = (0..ifds.len()).rev().find(|&k| gt(ifds[k].width, ifds[k].height)[1] <= px_lon).unwrap_or(0);
    let stride = px_day.floor().max(1.0) as i32;
    let l = &ifds[level];
    let g = gt(l.width, l.height);
    let ri = ((LAT - g[3]) / g[5]).floor() as usize;
    let (trow, rin) = (ri / l.th, ri % l.th);
    let c0 = (((lon.0 - g[0]) / g[1]).floor().max(0.0) as usize) / l.tw;
    let c1 = ((((lon.1 - g[0]) / g[1]).ceil() as usize).min(l.width) - 1) / l.tw;
    let d0 = days.0.floor() as i32;
    let d1 = days.1.ceil() as i32;
    let wanted: Vec<i32> = (d0..=d1).filter(|d| (d - d0) % stride == 0 && store.days.contains_key(d)).collect();
    let keys: Vec<(i32, usize)> = wanted.iter().flat_map(|&d| (c0..=c1).map(move |c| (d, c))).collect();
    let mut cost = Cost { planned: keys.len(), ..Default::default() };
    let missing: Vec<_> = {
        let held = store.hov_rows.lock().unwrap();
        keys.iter().filter(|&&(d, c)| !held.contains_key(&(d, level, c))).cloned().collect()
    };
    cost.held = keys.len() - missing.len();
    let got: Vec<_> = missing.par_iter().map(|&(d, c)| {
        let cg = store.cog(d);
        let (a, n, net) = cg.tile(&store.http, level, c, trow);
        let row = a[rin * l.tw..(rin + 1) * l.tw].to_vec();
        ((d, c), row, n, net)
    }).collect();
    for ((d, c), row, n, net) in got {
        cost.fetched += 1;
        if net {
            cost.bytes += n;
        }
        store.hov_rows.lock().unwrap().insert((d, level, c), Arc::new(row));
    }
    let rows = store.hov_rows.lock().unwrap();
    let mut out = vec![0u8; px[0] * px[1] * 4];
    for y in 0..px[1] {
        // Screen y grows downward; time grows upward on the axis.
        let day = days.1 - (y as f64 + 0.5) * px_day;
        let d = d0 + (((day - d0 as f64) / stride as f64).round() as i32) * stride;
        for x in 0..px[0] {
            let lonx = lon.0 + (x as f64 + 0.5) * px_lon;
            let ci = ((lonx - g[0]) / g[1]).floor();
            let mut rgba = [255, 255, 255, 0];
            if ci >= 0.0 && (ci as usize) < l.width {
                let ci = ci as usize;
                if let Some(r) = rows.get(&(d, level, ci / l.tw)) {
                    rgba = colour(r[ci % l.tw]);
                }
            }
            out[(y * px[0] + x) * 4..][..4].copy_from_slice(&rgba);
        }
    }
    (out, cost, json!({"level": level, "stride_days": stride, "lon_tiles": c1 - c0 + 1, "days": wanted.len()}))
}

fn ymd(d: Date) -> String {
    let (y, m, dd) = d.to_ymd();
    format!("{y}-{m:02}-{dd:02}")
}

fn comp() -> Composition {
    stack(Patch::new("map"), Patch::new("hov"))
}

fn build() -> PlotComposition {
    let mut map = Plot::new(&comp(), "map").bind("x", "lon").bind("y", "lat").bind("x2", "lon").bind("y2", "lat");
    map.add_axis(Axis::rail("lon", AxisPlacement::Cartesian(AxisSide::Bottom)));
    map.add_axis(Axis::rail("lat", AxisPlacement::Cartesian(AxisSide::Left)));
    let mut hov = Plot::new(&comp(), "hov").bind("x", "lon").bind("y", "day").bind("x2", "lon").bind("y2", "day");
    hov.add_axis(Axis::rail("lon", AxisPlacement::Cartesian(AxisSide::Bottom)));
    hov.add_axis(Axis::rail("day", AxisPlacement::Cartesian(AxisSide::Left)));
    hov.set_title(&format!("Hovmoller at {}S: longitude by day", -LAT));
    let d0 = Date::from_ymd(2024, 1, 1);
    let d1 = Date::from_ymd(2024, 4, 30);
    PlotComposition::new(&comp())
        .add_scale("lon", scale::continuous(-180.0..=180.0))
        .add_scale("lat", scale::continuous(-90.0..=90.0))
        .add_scale("day", scale::temporal(d0..=d1))
        .with_plot(map)
        .with_plot(hov)
}

fn render(view: &mut PlotComposition) -> Vec<u8> {
    let size = Size::new(W as f64, H as f64);
    let mut svg = SvgScene::with_config(size, DPI, SvgConfig::new().background(Some(Color::WHITE)));
    view.render(&mut svg, size, DPI);
    let mut text = Vec::new();
    write_svg_to(&mut text, &svg).unwrap();
    text
}

fn rasterize(svg: &[u8], path: &str) {
    let mut opt = resvg::usvg::Options::default();
    opt.fontdb_mut().load_system_fonts();
    let tree = resvg::usvg::Tree::from_data(svg, &opt).expect("parse svg");
    let s = tree.size().to_int_size();
    let mut pm = resvg::tiny_skia::Pixmap::new(s.width(), s.height()).unwrap();
    resvg::render(&tree, resvg::tiny_skia::Transform::identity(), &mut pm.as_mut());
    pm.save_png(path).unwrap();
}

struct Step {
    name: &'static str,
    on: &'static str,
    lon: Option<(f64, f64)>,
    days: Option<(Date, Date)>,
}

fn main() {
    let out = std::env::args().nth(1).unwrap_or_else(|| "out".into());
    std::fs::create_dir_all(&out).unwrap();
    let http = Http::new(std::env::var("HOVLINK_CACHE").unwrap_or_else(|_| "cache".into()).into());
    let days = day_index(&http);
    eprintln!("VRT: {} analysed_sst days, {}..{}", days.len(), days.keys().next().unwrap(), days.keys().last().unwrap());
    let store = Store { http, days, cogs: Default::default(), map_tiles: Default::default(), hov_rows: Default::default() };

    let d = Date::from_ymd;
    let steps = [
        Step { name: "world", on: "start", lon: None, days: None },
        Step { name: "zoom-map-to-southern-ocean", on: "map", lon: Some((100.0, 180.0)), days: None },
        Step { name: "zoom-map-to-tasman", on: "map", lon: Some((140.0, 165.0)), days: None },
        Step { name: "pan-hovmoller-east", on: "hov", lon: Some((150.0, 175.0)), days: None },
        Step { name: "zoom-hovmoller-to-february", on: "hov", lon: None, days: Some((d(2024, 2, 1), d(2024, 2, 29))) },
        Step { name: "pan-hovmoller-to-march", on: "hov", lon: None, days: Some((d(2024, 3, 1), d(2024, 3, 29))) },
    ];

    let mut view = build();
    // First render to learn the panel sizes from the layout.
    let _ = render(&mut view);
    let mut log = Vec::new();
    for (i, s) in steps.iter().enumerate() {
        let t0 = Instant::now();
        // The interaction: one panel changes a shared scale.
        if let Some((a, b)) = s.lon {
            view.update_scale("lon", |sc| sc.set_domain_continuous(a, b));
        }
        if let Some((a, b)) = s.days {
            view.update_scale("day", |sc| sc.set_domain_continuous(a, b));
        }
        // The listener: read the domains back, keep the map's aspect
        // (an inert, derived scale), plan, fetch, redraw.
        let lon = domain(&view, "lon");
        let dd = domain(&view, "day");
        let lay = view.last_layout().unwrap();
        let mb = lay.bounds_of("map").unwrap();
        let hb = lay.bounds_of("hov").unwrap();
        let mpx = [(mb.width() - 70.0).max(64.0) as usize, (mb.height() - 60.0).max(64.0) as usize];
        let hpx = [(hb.width() - 70.0).max(64.0) as usize, (hb.height() - 80.0).max(64.0) as usize];
        let span = (lon.1 - lon.0) * mpx[1] as f64 / mpx[0] as f64;
        let (mut la0, mut la1) = (LAT - span / 2.0, LAT + span / 2.0);
        if la0 < -90.0 {
            la1 += -90.0 - la0;
            la0 = -90.0;
        }
        if la1 > 90.0 {
            la0 = (la0 - (la1 - 90.0)).max(-90.0);
            la1 = 90.0;
        }
        view.update_scale("lat", |sc| sc.set_domain_continuous(la0, la1));
        let map_day = ((dd.0 + dd.1) / 2.0).round() as i32;

        let (mimg, mcost, minfo) = map_frame(&store, map_day, [lon.0, la0, lon.1, la1], mpx);
        let (himg, hcost, hinfo) = hov_frame(&store, lon, dd, hpx);

        let mut reg = ImageRegistry::new();
        reg.insert("sst", image(mpx[0], mpx[1], mimg));
        let date = Date::from_days(map_day);
        view.update_plot("map", |p| {
            *p = {
                let mut m = Plot::new(&comp(), "map").bind("x", "lon").bind("y", "lat").bind("x2", "lon").bind("y2", "lat").image_registry(reg);
                m.add_axis(Axis::rail("lon", AxisPlacement::Cartesian(AxisSide::Bottom)));
                m.add_axis(Axis::rail("lat", AxisPlacement::Cartesian(AxisSide::Left)));
                m.set_title(&format!("Step {i}: {} (on {}). GHRSST MUR SST, {} = centre of the Hovmoller's day scale", s.name, s.on, ymd(date)));
                m.add_geom(ImageGeom::builder().set("image", "sst").set("x", vec![lon.0]).set("x2", vec![lon.1]).set("y", vec![la0]).set("y2", vec![la1]).set("fit", "stretch").build());
                m.add_geom(SegmentGeom::builder().set("x", vec![lon.0]).set("x2", vec![lon.1]).set("y", vec![LAT]).set("y2", vec![LAT]).set("stroke", rgb8(230, 40, 40)).set("linewidth", 1.0_f64).build());
                m
            }
        });
        let mut reg = ImageRegistry::new();
        reg.insert("hov", image(hpx[0], hpx[1], himg));
        view.update_plot("hov", |p| {
            *p = {
                let mut h = Plot::new(&comp(), "hov").bind("x", "lon").bind("y", "day").bind("x2", "lon").bind("y2", "day").image_registry(reg);
                h.add_axis(Axis::rail("lon", AxisPlacement::Cartesian(AxisSide::Bottom)));
                h.add_axis(Axis::rail("day", AxisPlacement::Cartesian(AxisSide::Left)));
                h.set_title(&format!("Hovmoller at {}S: longitude by day (line = map day)", -LAT));
                h.add_geom(ImageGeom::builder().set("image", "hov").set("x", vec![lon.0]).set("x2", vec![lon.1]).set("y", vec![dd.0]).set("y2", vec![dd.1]).set("fit", "stretch").build());
                h.add_geom(SegmentGeom::builder().set("x", vec![lon.0]).set("x2", vec![lon.1]).set("y", vec![map_day as f64]).set("y2", vec![map_day as f64]).set("stroke", rgb8(230, 40, 40)).set("linewidth", 1.0_f64).build());
                h
            }
        });
        let svg = render(&mut view);
        let png = format!("{out}/frame-{i}-{}.png", s.name);
        rasterize(&svg, &png);
        let rec = json!({
            "step": i, "name": s.name, "on": s.on,
            "lon": [lon.0, lon.1], "lat": [la0, la1], "days": [ymd(Date::from_days(dd.0 as i32)), ymd(Date::from_days(dd.1 as i32))],
            "map": {"day": ymd(date), "px": mpx, "planned": mcost.planned, "held": mcost.held, "fetched": mcost.fetched, "bytes": mcost.bytes, "plan": minfo},
            "hov": {"px": hpx, "planned": hcost.planned, "held": hcost.held, "fetched": hcost.fetched, "bytes": hcost.bytes, "plan": hinfo},
            "seconds": (t0.elapsed().as_secs_f64() * 10.0).round() / 10.0,
        });
        eprintln!("{rec}");
        log.push(rec);
    }
    std::fs::write(format!("{out}/steps.json"), serde_json::to_string_pretty(&log).unwrap()).unwrap();
}
