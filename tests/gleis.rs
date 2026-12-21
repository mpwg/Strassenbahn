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
#[test]
fn normalspur_und_fahrdraht_am_haltepunkt() {
    use strassenbahn::{mesh::Mesh, world};
    let r = Route::load().unwrap();
    let mut m = Mesh::default();
    world::tracks(&mut m, &r).unwrap();
    let (p, f) = r.frame(r.at[0]);
    for (x, y) in [(-0.75, 0.055), (0.75, 0.055), (0., 5.6)] {
        assert!(
            m.vertices.iter().any(|v| {
                let d = glam::Vec2::new(v.position[0], v.position[2]) - p;
                d.dot(f).abs() < 4.
                    && (d.dot(f.perp()) - x).abs() < 0.06
                    && (v.position[1] - y).abs() < 0.012
            }),
            "Fehlender Kontakt bei {x}, {y}"
        );
    }
}

#[test]
fn gleis_laeuft_hinter_der_oper_weiter() {
    use strassenbahn::{mesh::Mesh, world};
    let r = Route::load().unwrap();
    let mut m = Mesh::default();
    world::tracks(&mut m, &r).unwrap();
    let (a, f) = r.frame(0.);
    for y in [0.055, 5.6] {
        assert!(m.vertices.iter().any(|v| {
            let p = glam::Vec2::new(v.position[0], v.position[2]);
            (p - a).distance(-f * 140.) < 2. && (v.position[1] - y).abs() < 0.001
        }));
    }
}
