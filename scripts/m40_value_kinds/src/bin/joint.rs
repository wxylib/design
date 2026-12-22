//! How rwarp's four BandNodata rules treat a (u, v) pair where one source
//! cell has u but no v. Prints the two target cells whose kernels see it.
use rwarp::transform::Transformer;
use rwarp::warp::*;

/// Target pixel (x, y) samples source pixel (x + 0.5, y + 0.5).
struct Shift;
impl Transformer for Shift {
    fn transform(&self, _d: bool, x: &mut [f64], y: &mut [f64]) -> Vec<bool> {
        x.iter_mut().for_each(|v| *v += 0.5);
        y.iter_mut().for_each(|v| *v += 0.5);
        vec![true; x.len()]
    }
}

fn run(nd: f32, ndv: Nodata, rule: BandNodata, alg: ResampleAlg) {
    // 4x4 source, two bands interleaved: u = 1, v = 1, except v at (2, 2)
    let mut data = Vec::new();
    for r in 0..4 {
        for c in 0..4 {
            data.push(1.0f32);
            data.push(if (r, c) == (2, 2) { nd } else { 1.0 });
        }
    }
    let buf = SourceBuffer { data: &data[..], ncol: 4, nrow: 4, nbands: 2, col_off: 0, row_off: 0 };
    let mut o = WarpOptions::new(alg).with_src_nodata(ndv);
    o.band_nodata = rule;
    let out = warp(&Shift, &buf, 3, 3, &o);
    let px = |c: usize, r: usize| (out[(r * 3 + c) * 2], out[(r * 3 + c) * 2 + 1]);
    println!("{rule:?} {alg:?} nodata {nd}: dst(1,1) = {:?}  dst(2,2) = {:?}", px(1, 1), px(2, 2));
}

fn main() {
    for alg in [ResampleAlg::Bilinear, ResampleAlg::NearestNeighbour] {
        for rule in [BandNodata::Partial, BandNodata::Unified, BandNodata::PerBand, BandNodata::AnyBand] {
            run(-9999.0, Nodata::Value(-9999.0), rule, alg);
            run(f32::NAN, Nodata::None, rule, alg);
        }
    }
}
