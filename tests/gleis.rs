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

#[test]
fn gleisdecke_und_rollkanten_folgen_beiden_achsen() {
    use strassenbahn::{mesh::Mesh, world};
    let r = Route::load().unwrap();
    let mut m = Mesh::default();
    world::tracks(&mut m, &r).unwrap();
    let triangles = m.vertices.len() / 3;
    eprintln!("Gleise, Fahrleitung und Haltestellen insgesamt {triangles} Dreiecke");
    // Das frühere flache Profil benötigte bereits 254.680 Dreiecke.
    assert!(triangles < 320_000);
    for &s in &r.at {
        let (p, f) = r.frame(s);
        for offset in [0., -3.25] {
            let near = |x: f32, material: u32| {
                m.vertices.iter().any(|v| {
                    if v.color >> 24 != material {
                        return false;
                    }
                    let d = glam::Vec2::new(v.position[0], v.position[2]) - p;
                    d.dot(f).abs() < 3.
                        && (d.dot(f.perp()) - offset - x).abs() < 0.02
                        && (v.position[1] - 0.055).abs() < 0.001
                })
            };
            for side in [-1., 1.] {
                assert!(
                    near(side * 1.435 / 2., 10),
                    "Fahrkante fehlt bei {s}, {offset}, {side}"
                );
            }
            assert!(
                m.vertices.iter().any(|v| {
                    let [along, cross] = v.uv;
                    let d = glam::Vec2::new(v.position[0], v.position[2]) - p;
                    matches!(v.color >> 24, 2 | 16)
                        && (along - s).abs() < 3.
                        && (d.dot(f.perp()) - cross - offset).abs() < 0.03
                }),
                "Gleisdecke fehlt bei {s}, {offset}"
            );
        }
    }
}

#[test]
fn fahrdraht_erreicht_beide_schleifleisten_auch_im_bogen() {
    use glam::Vec2;
    use strassenbahn::{mesh::Mesh, world};
    let r = Route::load().unwrap();
    let mut m = Mesh::default();
    world::tracks(&mut m, &r).unwrap();
    let profile: serde_json::Value = assets::load_json("bahn/profil.json").unwrap();
    let wire = u32::from_str_radix(profile["line"]["contact"][1].as_str().unwrap(), 16).unwrap();
    // Die waagrechte Fläche des Fahrdrahts liefert die beiden Endpunkte.
    let segments: Vec<_> = m
        .vertices
        .as_chunks::<6>()
        .0
        .iter()
        .filter(|quad| {
            quad.iter()
                .all(|v| v.color == wire && (v.position[1] - 5.60).abs() < 0.001)
        })
        .map(|q| {
            let p = |i: usize| Vec2::new(q[i].position[0], q[i].position[2]);
            ((p(0) + p(4)) * 0.5, (p(1) + p(2)) * 0.5)
        })
        .collect();
    for (i, points) in r.route.windows(3).enumerate() {
        let normal = (points[2] - points[0]).normalize().perp();
        for offset in [0., -3.25] {
            let p = points[1] + offset * normal;
            assert!(
                segments.iter().any(|&(a, b)| {
                    let d = b - a;
                    let t = ((p - a).dot(d) / d.length_squared()).clamp(0., 1.);
                    p.distance(a + t * d) < 0.31
                }),
                "Fahrdraht fehlt am Achspunkt {}, Gleis {offset}",
                i + 1
            );
        }
    }
    for s in r.switches.iter().copied() {
        let (p, _) = r.frame(s);
        let starts: Vec<_> = segments
            .iter()
            .filter(|(a, _)| p.distance(*a) < 0.7)
            .collect();
        assert_eq!(starts.len(), 2, "Fahrdrahtabzweig bei {s}");
        assert!(starts[0].0.distance(starts[1].0) < 0.001);
    }
}
