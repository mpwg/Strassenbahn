// SPDX-License-Identifier: AGPL-3.0-or-later
//! Rillenschienen, eingedeckter Oberbau und abschnittsweise Querabspannung.
use super::{LIT, Mat4, Mesh, Result, Route, Vec2, Vec3, assets, basis, ensure, xyz};
use crate::model::Model;
use serde::Deserialize;

#[derive(Clone, Copy, Deserialize)]
#[serde(try_from = "String")]
struct Paint(u32);

impl TryFrom<String> for Paint {
    type Error = std::num::ParseIntError;
    fn try_from(value: String) -> Result<Self, Self::Error> {
        u32::from_str_radix(&value, 16).map(Self)
    }
}

#[derive(Deserialize)]
struct Block(f32, f32, f32, f32, f32, f32, Paint);

#[derive(Deserialize)]
struct Bed {
    half_width: f32,
    panel: usize,
    joint: f32,
    border: f32,
    seam: Paint,
    edging: Paint,
    plate: Paint,
    casting: Paint,
    slots: Paint,
}

#[derive(Deserialize, Clone, Copy)]
struct Cable(f32, Paint);

#[derive(Deserialize)]
struct Line {
    hanger: f32,
    anchor: f32,
    contact: Cable,
    support: Cable,
    insulator: Cable,
    clamp: Cable,
}

#[derive(Deserialize)]
struct Profile {
    gauge: f32,
    between: f32,
    wire: f32,
    bands: Vec<(f32, f32, f32, f32, Paint)>,
    surfaces: Vec<(isize, Paint, Paint)>,
    bed: Bed,
    mast: Vec<(f32, f32, f32, f32, Paint)>,
    line: Line,
    turnout: Vec<Block>,
    check_rail: Vec<(f32, f32, f32, Paint)>,
    platform: Vec<Block>,
    furniture: Vec<(Model, f32, f32, f32)>,
}

#[derive(Deserialize)]
struct Span(usize, f32, usize, usize);

#[derive(Deserialize)]
struct Layout {
    poles: Vec<Vec2>,
    spans: Vec<Vec<Span>>,
    junctions: Vec<usize>,
}

fn blocks(m: &mut Mesh, list: &[Block], p: Vec2, f: Vec2) {
    for &Block(x, y, z, w, h, d, Paint(c)) in list {
        m.cuboid(
            xyz(p + f.perp() * x - f * z, y),
            Vec3::new(w, h, d),
            f.x.atan2(-f.y),
            c,
        );
    }
}

pub(super) fn ribbon(m: &mut Mesh, a: Vec2, b: Vec2, w: f32, h: f32, color: u32) {
    let n = (b - a).normalize_or_zero().perp() * w * 0.5;
    m.quad(
        xyz(a - n, h),
        xyz(b - n, h),
        xyz(b + n, h),
        xyz(a + n, h),
        color,
    );
}

#[derive(Clone, Copy)]
struct Axis {
    p: Vec2,
    n: Vec2,
}

impl Axis {
    fn at(self, x: f32) -> Vec2 {
        self.p + self.n * x
    }
    fn along(self, x: f32) -> Self {
        Self {
            p: self.at(x),
            ..self
        }
    }
}

fn frames(path: &[Vec2]) -> impl Iterator<Item = Axis> {
    path.iter().enumerate().map(|(i, &p)| {
        let delta = path[(i + 1).min(path.len() - 1)] - path[i.saturating_sub(1)];
        Axis {
            p,
            n: delta.normalize().perp(),
        }
    })
}

fn rails(m: &mut Mesh, profile: &Profile, a: Axis, b: Axis, lift: f32) {
    // Geneigte Flanken und Rillenboden teilen Kanten mit dem Nachbarband.
    for side in [-1., 1.] {
        for &(lo, hi, y, z, Paint(color)) in &profile.bands {
            let at = |axis: Axis, x: f32, h: f32| {
                xyz(axis.at(side * (profile.gauge * 0.5 + x)), h + lift)
            };
            m.quad(
                at(a, lo, y),
                at(b, lo, y),
                at(b, hi, z),
                at(a, hi, z),
                color,
            );
        }
    }
}

fn access_cover(m: &mut Mesh, bed: &Bed, axis: Axis) {
    let cross = |m: &mut Mesh, s: f32, length, width, height, paint: Paint| {
        let center = axis.p - axis.n.perp() * s;
        let edge = axis.n * length;
        ribbon(m, center - edge, center + edge, width, height, paint.0);
    };
    cross(m, 0., 0.28, 0.43, 0.022, bed.plate);
    cross(m, 0., 0.249, 0.37, 0.026, bed.casting);
    for j in -2..=2 {
        cross(m, j as f32 * 0.069, 0.196, 0.033, 0.030, bed.slots);
    }
}

impl Bed {
    fn surface(&self, m: &mut Mesh, [a, b]: [Axis; 2], [s, t]: [isize; 2], material: Paint) {
        let paved = material.0 >> 24 == 16;
        // Schutzwegstreifen bleiben bei eingedeckten Straßenquerungen sichtbar.
        let h = if paved { 0.012 } else { -0.009 };
        let w = self.half_width;
        let start = m.vertices.len();
        m.quad(
            xyz(a.at(-w), h),
            xyz(b.at(-w), h),
            xyz(b.at(w), h),
            xyz(a.at(w), h),
            material.0,
        );
        let (s0, s1) = (s as f32, t as f32);
        for (v, uv) in m.vertices[start..].iter_mut().zip([
            [s0, -w],
            [s1, -w],
            [s1, w],
            [s1, w],
            [s0, w],
            [s0, -w],
        ]) {
            v.uv = uv;
        }
        if !paved {
            return;
        }
        for side in [-1., 1.] {
            let x = w * side;
            let y = (w + self.border) * side;
            m.quad(
                xyz(a.at(x), h),
                xyz(b.at(x), h),
                xyz(b.at(y), -0.011),
                xyz(a.at(y), -0.011),
                self.edging.0,
            );
            let edge = x - side * 0.036;
            m.quad(
                xyz(a.at(x), 0.016),
                xyz(b.at(x), 0.016),
                xyz(b.at(edge), 0.016),
                xyz(a.at(edge), 0.016),
                self.seam.0,
            );
        }
        if s.rem_euclid(self.panel as isize) == 0 {
            ribbon(m, a.at(-w), a.at(w), self.joint, 0.019, self.seam.0);
        }
    }
}

const LEAD: usize = 140;

fn main_line(m: &mut Mesh, profile: &Profile, path: &[Axis]) {
    let bed = &profile.bed;
    let mut i = 0;
    while i < path.len() - 1 {
        let s = i as isize - LEAD as isize;
        let next = bed.panel - s.rem_euclid(bed.panel as isize) as usize;
        let end = (i + next).min(path.len() - 1);
        // Die Achse wird in Metern abgetastet. Auf Geraden reicht eine
        // Querschnittsreihe je Platte, im Bogen bleiben alle Stützpunkte.
        let straight = (i + 1..end).all(|j| {
            let u = (j - i) as f32 / (end - i) as f32;
            path[j].p.distance(path[i].p.lerp(path[end].p, u)) < 0.003
        });
        let j = if straight { end } else { i + 1 };
        let section = profile.surfaces.partition_point(|entry| entry.0 <= s);
        let (_, right, left) = profile.surfaces[section - 1];
        for (shift, material, phase) in [(0., right, 0), (-profile.between, left, 7)] {
            let [a, b] = [path[i], path[j]].map(|axis| axis.along(shift));
            bed.surface(m, [a, b], [s, j as isize - LEAD as isize], material);
            rails(m, profile, a, b, 0.);
            if s.rem_euclid(bed.panel as isize * 13) == phase * bed.panel as isize {
                access_cover(
                    m,
                    bed,
                    Axis {
                        p: a.p - a.n.perp() * 0.72,
                        ..a
                    },
                );
            }
        }
        i = j;
    }
}

fn pole(m: &mut Mesh, p: Vec2, profile: &Profile) {
    const SIDES: usize = 6;
    let ring = std::array::from_fn::<_, SIDES, _>(|i| {
        Vec2::from_angle(std::f32::consts::TAU * i as f32 / SIDES as f32)
    });
    for &(y, r, top, radius, Paint(color)) in &profile.mast {
        for i in 0..SIDES {
            let (a, b) = (ring[i], ring[(i + 1) % SIDES]);
            let (lo, hi) = (xyz(p + a * r, y), xyz(p + b * r, y));
            let apex = xyz(p + b * radius, top);
            if radius == 0. {
                m.tri(lo, hi, apex, color);
            } else {
                m.quad(lo, hi, apex, xyz(p + a * radius, top), color);
            }
        }
    }
}

// Zwei gekreuzte Streifen bleiben auch im Blick von unten sichtbar.
fn cable(m: &mut Mesh, a: Vec3, b: Vec3, Cable(d, Paint(c)): Cable) {
    let v = (b - a).normalize();
    let x = if v.y.abs() > 0.99 {
        Vec3::X
    } else {
        v.cross(Vec3::Y).normalize()
    };
    for n in [x, v.cross(x)] {
        let n = n * d * 0.5;
        m.quad(a - n, b - n, b + n, a + n, c);
    }
}

fn suspended(
    m: &mut Mesh,
    profile: &Profile,
    layout: &Layout,
    path: &[Axis],
    index: usize,
) -> Result<()> {
    let line = &profile.line;
    let stations = &layout.spans[index];
    ensure!(
        stations.first().is_some_and(|s| s.0 == 0)
            && stations.last().is_some_and(|s| s.0 == path.len() - 1)
            && stations.windows(2).all(|pair| pair[0].0 < pair[1].0),
        "Ungültige Stützpunkte in bahn/aufhaengung.json, Strang {index}"
    );
    let mut last = None;
    for &Span(i, stagger, left, right) in stations {
        ensure!(
            left < layout.poles.len() && right < layout.poles.len() && stagger.abs() < 0.4,
            "Fehlerhafte Abspannung in bahn/aufhaengung.json, Strang {index}, Punkt {i}"
        );
        let axis = path[i];
        let contact = xyz(axis.at(stagger), profile.wire);
        let opposing = xyz(axis.at(-profile.between - stagger), profile.wire);
        let both = index == 0;
        if let Some((a, b)) = last {
            cable(m, a, contact, line.contact);
            if both {
                cable(m, b, opposing, line.contact);
            }
        }
        last = Some((contact, opposing));
        if !both && i == 0 {
            // Am Abzweig trägt der Halter des Stammgleises beide Drähte.
            continue;
        }
        let height = Vec3::Y * line.hanger;
        for (pole, point) in [
            (left, if both { opposing } else { contact }),
            (right, contact),
        ] {
            let anchor = xyz(layout.poles[pole], line.anchor);
            let joint = point + height;
            let arm = (anchor - joint).normalize();
            let mut start = joint;
            for distance in [0.76, 0.87, 0.98] {
                let end = joint + arm * distance;
                cable(m, start, end, line.support);
                start = end + arm * 0.075;
                cable(m, end, start, line.insulator);
            }
            cable(m, start, anchor, line.support);
            // Die Schrägstütze greift unter dem Quertragseil an.
            cable(m, joint + arm * 1.52, point + Vec3::Y * 0.12, line.support);
        }
        if both {
            cable(m, contact + height, opposing + height, line.support);
        }
        for point in [contact, opposing]
            .into_iter()
            .take(if both { 2 } else { 1 })
        {
            cable(m, point, point + height * 0.44, line.support);
            cable(
                m,
                point + height * 0.44,
                point + height * 0.82,
                line.insulator,
            );
            cable(m, point + height * 0.82, point + height, line.support);
            let clamp = xyz(axis.n.perp() * 0.19, 0.);
            let base = point + Vec3::Y * line.clamp.0 * 0.5;
            cable(m, base - clamp, base + clamp, line.clamp);
        }
    }
    Ok(())
}

// Gegenüber dem Herzstück liegt ein Radlenker mit aufgeweiteten Enden.
fn turnout(m: &mut Mesh, profile: &Profile, r: &Route, s: f32, branch: &[Vec2]) {
    let (p, f) = r.frame(s);
    blocks(m, &profile.turnout, p, f);
    let Some((at, x)) = branch
        .iter()
        .map(|&q| r.project(q))
        .find(|&(_, x)| x.abs() >= profile.gauge)
    else {
        return;
    };
    for &(width, inset, h, Paint(color)) in &profile.check_rail {
        let edge = |z: f32, w: f32| {
            let (p, f) = r.frame(at + z);
            let flare = (z.abs() - 1.36).max(0.) * 0.14;
            xyz(
                p - f.perp() * x.signum() * (profile.gauge * 0.5 - inset - flare + w),
                h,
            )
        };
        for [a, b] in [[-1.92, -1.36], [-1.36, 0.], [0., 1.36], [1.36, 1.92]] {
            m.quad(
                edge(a, 0.),
                edge(a, width),
                edge(b, width),
                edge(b, 0.),
                color,
            );
        }
    }
}

pub fn tracks(m: &mut Mesh, r: &Route) -> Result<()> {
    let profile: Profile = assets::load_json("bahn/profil.json")?;
    let layout: Layout = assets::load_json("bahn/aufhaengung.json")?;
    ensure!(
        (1..=64).contains(&profile.bed.panel)
            && profile.gauge > 0.
            && profile.between > profile.gauge
            && profile.wire > 3.
            && !profile.bands.is_empty()
            && profile.bands.iter().all(|&(lo, hi, _, _, _)| lo < hi)
            && profile
                .surfaces
                .first()
                .is_some_and(|s| s.0 <= -(LEAD as isize))
            && profile.surfaces.windows(2).all(|p| p[0].0 < p[1].0),
        "Ungültiges Profil in bahn/profil.json"
    );
    let branches: Vec<Vec<Vec2>> = assets::load_json("bahn/abzweige.json")?;
    ensure!(
        branches.len() == r.switches.len(),
        "Weichen in bahn/abzweige.json fehlen"
    );
    ensure!(
        layout.spans.len() == branches.len() + 1 && layout.junctions.len() == branches.len(),
        "Abspannungen in bahn/aufhaengung.json fehlen"
    );
    let (a, t) = r.frame(0.);
    let lead = (1..=LEAD).rev().map(|d| Axis {
        p: a - d as f32 * t,
        n: t.perp(),
    });
    let path: Vec<_> = lead.chain(frames(&r.route)).collect();
    main_line(m, &profile, &path);
    for &p in &layout.poles {
        pole(m, p, &profile);
    }
    suspended(m, &profile, &layout, &path, 0)?;
    for (i, branch) in branches.iter().enumerate() {
        ensure!(
            branch.len() > 2 && branch.windows(2).all(|p| p[0].distance(p[1]) > 0.01),
            "Leeres Gleis in bahn/abzweige.json"
        );
        let mut points: Vec<_> = frames(branch).collect();
        for pair in points.windows(2) {
            rails(m, &profile, pair[0], pair[1], 0.005);
        }
        turnout(m, &profile, r, r.switches[i], branch);
        let root = layout.junctions[i];
        ensure!(
            path.get(root)
                .is_some_and(|p| p.p.distance(branch[0]) < 0.7)
                && layout.spans[0].iter().any(|s| s.0 == root && s.1 == 0.),
            "Drahtanschluss fehlt in bahn/aufhaengung.json, Weiche {i}"
        );
        points[0] = path[root];
        suspended(m, &profile, &layout, &points, i + 1)?;
    }
    for (&s, name) in r.at.iter().zip(&r.names) {
        let (p, f) = r.frame(s);
        let n = f.perp();
        blocks(m, &profile.platform, p, f);
        for (model, x, z, yaw) in &profile.furniture {
            let (p, f) = r.frame(s - *z);
            model.place(
                m,
                basis(xyz(p + f.perp() * *x, 0.218), f) * Mat4::from_rotation_y(*yaw),
            );
        }
        let face = xyz(p + n * 3.39 - f * 1.15, 0.);
        let disk = face + Vec3::Y * 3.35;
        let edge = |i: usize| {
            let a = i as f32 * std::f32::consts::TAU / 32.;
            disk + (xyz(n, 0.) * a.cos() + Vec3::Y * a.sin()) * 0.49
        };
        let depth = xyz(f, 0.) * 0.105;
        for i in 0..32 {
            m.quad(
                edge(i) - depth,
                edge(i + 1) - depth,
                edge(i + 1) + depth,
                edge(i) + depth,
                0xb40d2b,
            );
        }
        let label = name.to_uppercase();
        for side in [1., -1.] {
            let u = xyz(n * side, 0.);
            let normal = xyz(-f * side, 0.);
            let row = |m: &mut Mesh, label: &str, x: f32, y: f32, z: f32, w: f32, c: u32| {
                let k = w / (label.chars().count() * 6) as f32;
                m.text(
                    face + u * (x - w * 0.5) + normal * z + Vec3::Y * (y + 3.5 * k),
                    u * k,
                    -Vec3::Y * k,
                    label,
                    c,
                );
            };
            let center = disk + normal * 0.105;
            // Die rote Einfassung ist ein Ring. Getrennte Flächen vermeiden Tiefenkonflikte.
            for i in 0..32 {
                let outer = edge(i) + normal * 0.105;
                let next = edge(i + 1) + normal * 0.105;
                let a = center.lerp(outer, 0.855);
                let b = center.lerp(next, 0.855);
                m.quad(outer, next, b, a, 0xd7162e);
                m.tri(center, a, b, 0xfffcf4);
            }
            row(m, "HALTE", 0., 3.45, 0.125, 0.63, 0xb40d2b);
            row(m, "STELLE", 0., 3.26, 0.125, 0.68, 0xb40d2b);
            let width = 1.59_f32.min(label.chars().count() as f32 * 0.15);
            if side > 0. {
                row(m, "1", -0.83, 2.56, 0.132, 0.17, 0xffffff);
                row(m, &label, 0.17, 2.56, 0.081, width, 0x192331);
                row(m, "1 PRATER", 0., 2.17, 0.132, 0.7, LIT | 0xfbb33d);
                row(m, "3 MIN", 0., 1.98, 0.132, 0.44, LIT | 0xfbb33d);
            } else {
                row(m, &label, 0., 2.56, 0.081, width, 0x192331);
            }
        }
    }
    Ok(())
}
