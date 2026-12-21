// SPDX-License-Identifier: AGPL-3.0-or-later
use strassenbahn::{assets, route::Route};
#[test]
fn alle_abzweige_beginnen_an_der_passenden_weiche() {
    let r = Route::load().unwrap();
    let branches: Vec<Vec<glam::Vec2>> = assets::load_json("bahn/abzweige.json").unwrap();
    assert_eq!(branches.len(), r.switches.len());
    for (i, path) in branches.iter().enumerate() {
        let (p, f) = r.frame(r.switches[i]);
        assert!(p.distance(path[0]) < 0.2);
        assert!(path.len() > 2 && p.distance(*path.last().unwrap()) > 3.);
        assert!((path[1] - p).normalize().dot(f) > 0.88);
    }
}
