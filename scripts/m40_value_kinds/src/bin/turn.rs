//! The turn from rwarp's existing Transformer::jacobian, with no CRS
//! knowledge of its own: invert the target-to-source pixel Jacobian at each
//! target cell and read off the image of the source's east axis. Checked
//! against the closed form for lon/lat to EPSG:3031 (east turns by minus
//! the longitude).
use rwarp::transform::{GenImgProjTransformer, Transformer};
fn main() {
    // BRAN-like source: 0.1 deg lon/lat, 75S..75N; target EPSG:3031 at 10 km
    let sgt = [0.0, 0.1, 0.0, 75.0, 0.0, -0.1];
    let res = 10_000.0;
    let dgt = [-4_000_000.0, res, 0.0, 4_000_000.0, 0.0, -res];
    let t = GenImgProjTransformer::new("EPSG:4326", sgt, "EPSG:3031", dgt).unwrap()
        .with_source_size([3600, 1500]);
    let mut worst = 0.0f64; let mut n = 0;
    for row in (0..800).step_by(37) { for col in (0..800).step_by(41) {
        let (x, y) = (col as f64 + 0.5, row as f64 + 0.5);
        let Some(j) = t.jacobian(true, x, y) else { continue };
        let mut sx = [x]; let mut sy = [y];
        if !t.transform(true, &mut sx, &mut sy)[0] { continue }
        let lon = sgt[0] + sx[0] * sgt[1];
        let lat = sgt[3] + sy[0] * sgt[5];
        if lat < -75.0 || lat > -40.0 { continue }
        // invert: columns = dst pixels per src pixel step (col = east, row = south)
        let d = j[0][0]*j[1][1] - j[0][1]*j[1][0];
        let k = [[ j[1][1]/d, -j[0][1]/d], [-j[1][0]/d, j[0][0]/d]];
        // image of east (src col axis) in target axes: x right, y up (rows go down)
        let (ex, ey) = (k[0][0], -k[1][0]);
        let ang = ey.atan2(ex).to_degrees();
        let want = -lon; // m39: east turns by minus the longitude in 3031
        let mut dd = (ang - want + 540.0).rem_euclid(360.0) - 180.0;
        dd = dd.abs(); worst = worst.max(dd); n += 1;
        // conformal check: angle between east and north images is 90 deg
        let (nx, ny) = (-k[0][1], k[1][1]);
        let orth = (ex*nx + ey*ny) / (ex.hypot(ey) * nx.hypot(ny));
        if n % 40 == 0 { println!("lon {lon:8.2} lat {lat:7.2} east angle {ang:8.3} want {want:8.3} cos(east,north) {orth:.2e}"); }
    }}
    println!("cells {n}, worst angle error {worst:.2e} deg");
}
