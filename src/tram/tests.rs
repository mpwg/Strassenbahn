// SPDX-License-Identifier: AGPL-3.0-or-later
use super::*;

fn visible(m: &Mesh, origin: Vec3, ray: Vec3, limit: f32) -> bool {
    // Möller-Trumbore ohne Rückseitenfilter, wie der Renderer.
    m.vertices.as_chunks::<3>().0.iter().any(|tri| {
        let a = Vec3::from(tri[0].position);
        let b = Vec3::from(tri[1].position) - a;
        let c = Vec3::from(tri[2].position) - a;
        let p = ray.cross(c);
        let det = b.dot(p);
        if det.abs() < 1e-8 {
            return false;
        }
        let t = origin - a;
        let u = t.dot(p) / det;
        let v = ray.dot(t.cross(b)) / det;
        let d = c.dot(t.cross(b)) / det;
        u >= 0. && v >= 0. && u + v <= 1. && d > 0. && d < limit
    })
}

fn straight(t: &Tram, opening: f32, cab: bool, speed: f32) -> Mesh {
    let mut m = Mesh::default();
    t.render(&mut m, |d| Vec2::Y * d, opening, cab, speed);
    m
}

#[test]
fn doors_clear_the_passage_on_the_right() {
    for car in fleet().unwrap() {
        let closed = straight(car, 0., false, 0.);
        let open = straight(car, 1., false, 0.);
        for &d in &car.doors {
            let from = Vec3::new(1.7, 1.25, d + 0.13);
            assert!(
                visible(&closed, from, Vec3::NEG_X, 0.7),
                "Tür fehlt bei {d}"
            );
            assert!(
                !visible(&open, from, Vec3::NEG_X, 0.7),
                "Tür versperrt bei {d}"
            );
        }
    }
}

#[test]
fn windscreen_has_an_unobstructed_sightline_to_track_and_signals() {
    for car in fleet().unwrap() {
        let cab = straight(car, 0., true, 0.);
        for y in [-0.19, 0., 0.20] {
            for x in [-0.38, 0., 0.38] {
                assert!(
                    !visible(&cab, car.eye, Vec3::new(x, y, -1.), 5.),
                    "Sicht versperrt bei {x}, {y}"
                );
            }
        }
        let running = straight(car, 0., true, 10.);
        let changed = cab
            .vertices
            .iter()
            .zip(&running.vertices)
            .any(|(a, b)| a.position != b.position || a.color != b.color);
        assert!(changed, "Tacho reagiert nicht");
    }
}

#[test]
fn curve_keeps_bogies_on_track_and_the_car_body_rigid() {
    let track = |d: f32| Vec2::from_angle(d / 24.) * 24.;
    for car in fleet().unwrap() {
        let mut mesh = Mesh::default();
        car.render(&mut mesh, track, 0.5, false, 8.);
        let wheels = mesh.vertices.rchunks_exact(car.bogie.vertices.len());
        for (&d, verts) in car.bogies.iter().rev().zip(wheels) {
            for v in verts
                .iter()
                .filter(|v| (v.position[1] - 0.055).abs() < 0.001)
            {
                let p = Vec2::new(v.position[0], v.position[2]);
                assert!(
                    ((p.length() - 24.).abs() - 0.7175).abs() < 0.1,
                    "Entgleisung bei {d}"
                );
            }
        }
        for part in &car.sections {
            let pose = part.pose(&track);
            let start = pose.transform_point3(part.start * Vec3::Z);
            let end = pose.transform_point3(part.end * Vec3::Z);
            assert!((end.distance(start) - (part.end - part.start)).abs() < 0.001);
        }
    }
}

#[test]
fn the_rail_joint_sound_triggers_once_per_axle() {
    for (kind, count) in [10, 4, 6, 6].into_iter().enumerate() {
        let wheels = axles(kind);
        assert_eq!(wheels.len(), count);
        assert!(wheels.windows(2).all(|p| p[0] < p[1]));
        assert!(wheels.iter().all(|&d| d > 0. && d < length(kind)));
    }
}

#[test]
fn rotating_in_the_cab_reveals_its_ceiling_and_partition() {
    for car in fleet().unwrap() {
        let cab = straight(car, 0., true, 0.);
        for d in [Vec3::Y, Vec3::Z, Vec3::NEG_Y] {
            assert!(
                visible(&cab, car.eye, d, 2.),
                "Offene Kabine in Blickrichtung {d}"
            );
        }
        let moving = straight(car, 1., true, 8.56);
        assert_eq!(
            cab.vertices.len(),
            moving.vertices.len(),
            "Instabile Bewegungsvektoren"
        );
    }
}

#[test]
fn rejects_bogies_outside_the_body_and_doors_across_a_bellows() {
    let mut car = load().unwrap().remove(0);
    car.bogies.swap(0, 1);
    assert!(car.verify().is_err());
    car.bogies.swap(0, 1);
    let pivot = car.bogies[0];
    car.bogies[0] = 0.1;
    assert!(car.verify().is_err());
    car.bogies[0] = pivot;
    car.doors[1] = car.sections[0].end - 0.05;
    assert!(car.verify().is_err());
}

#[test]
fn opposing_tram_faces_the_other_way_on_the_left_track_with_its_own_display() {
    let line = Route::load().unwrap();
    let s = line.at[0] + 74.;
    let (here, f) = line.frame(s);
    for kind in 0..4 {
        let mut m = Mesh::default();
        opposing(&mut m, &line, kind, s, 3.3, 10.);
        let mut near = Mesh::default();
        draw(&mut near, &line, kind, s, 0., false, 10.);
        let amber = |m: &Mesh| m.vertices.iter().filter(|v| v.color == 0x01fc921c).count();
        assert_ne!(amber(&m), amber(&near));
        let p = here - f.perp() * 3.3;
        let points = m
            .vertices
            .iter()
            .map(|v| Vec2::new(v.position[0], v.position[2]) - p);
        assert!(points.clone().all(|d| d.dot(f) > -0.1));
        assert!(points.clone().any(|d| d.dot(f) > length(kind) - 0.25));
        assert!(
            points
                .filter(|d| d.dot(f) < 1.)
                .all(|d| d.dot(f.perp()).abs() < 1.8)
        );
    }
}

#[test]
fn door_status_reaches_both_the_control_and_the_indicators() {
    for car in fleet().unwrap() {
        let closed = straight(car, 0., true, 0.);
        let open = straight(car, 1., true, 0.);
        let mut min_x = f32::INFINITY;
        let mut max_x = f32::NEG_INFINITY;
        for (off, on) in closed.vertices.iter().zip(&open.vertices) {
            if off.color != on.color {
                min_x = min_x.min(on.position[0]);
                max_x = max_x.max(on.position[0]);
            }
        }
        assert!(max_x - min_x > 0.1, "Nur der einzelne Türtaster reagiert");
    }
}

#[test]
fn distant_opposing_tram_saves_at_least_half_the_triangles() {
    let line = Route::load().unwrap();
    let s = line.at[0] + 74.;
    for kind in 0..4 {
        let mut near = Mesh::default();
        let mut far = Mesh {
            detail_eye: Some(Vec3::splat(1e4)),
            ..Mesh::default()
        };
        opposing(&mut near, &line, kind, s, 3.3, 10.);
        opposing(&mut far, &line, kind, s, 3.3, 10.);
        let (n, f) = (near.vertices.len() / 3, far.vertices.len() / 3);
        assert!(
            f > 0 && f * 2 < n,
            "Typ {kind} zeichnet in der Ferne {f} von {n} Dreiecken"
        );
    }
}

#[test]
fn mobile_kontaktflaechen_folgen_jedem_wagenkasten_unterhalb_der_schienenkoepfe() {
    use crate::mesh::{Frustum, MeshView};
    for t in fleet().unwrap() {
        let mut m = Mesh {
            view: Some(MeshView {
                frustum: Frustum::new(Mat4::IDENTITY),
                eye: Vec3::Y,
                lod_scale: 1.,
            }),
            ..Mesh::default()
        };
        t.exterior(&mut m, |s| Vec2::new(0., s), 0., false);
        let shade: Vec<_> = m.vertices.iter().filter(|v| v.color >> 24 == 14).collect();
        assert_eq!(shade.len(), 6 * t.sections.len());
        assert!(
            shade
                .iter()
                .all(|v| (0.03..0.054).contains(&v.position[1]) && v.position[0].abs() < 1.45)
        );
    }
}
