// SPDX-License-Identifier: AGPL-3.0-or-later
//! Ein Wagenkasten ist starr und folgt der Sehne zwischen zwei Führungspunkten.
//! Die nachgeführten Radsätze, Gelenke und Türflügel haben eigene Bezugsrahmen.
use crate::{
    assets,
    mesh::{Mesh, xyz},
    model::Model,
    route::Route,
};
use anyhow::{Context, Result, ensure};
use glam::{Mat4, Vec2, Vec3};
use serde::Deserialize;
use std::sync::OnceLock;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Fleet {
    format: u32,
    types: [String; 4],
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Tram {
    length: f32,
    half_width: f32,
    eye: Vec3,
    sections: Vec<Section>,
    bogie: Model,
    bogies: Vec<f32>,
    axle_spacing: f32,
    connections: Vec<Model>,
    doors: Vec<f32>,
    door: Door,
    cab: Model,
    lamp: Model,
    door_open_color: u32,
    dial: Option<Dial>,
    digital: Option<Digital>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Section {
    start: f32,
    end: f32,
    guides: [f32; 2],
    shell: Model,
    /// Geschlossene Türen, vereinfachte Innenansicht für die Gegenrichtung.
    distant: Option<Model>,
    destination: Option<[Model; 2]>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Door {
    leaves: [Model; 2],
    lift: f32,
    travel: f32,
    swing: f32,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Dial {
    pointer: Model,
    axis: Vec3,
    pivot: Vec3,
    radians_per_kmh: f32,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Digital {
    digits: [Model; 10],
    step: Vec3,
}

fn fleet() -> Result<&'static [Tram]> {
    static DATA: OnceLock<Result<Vec<Tram>, String>> = OnceLock::new();
    DATA.get_or_init(|| load().map_err(|e| format!("{e:#}")))
        .as_deref()
        .map_err(|e| anyhow::anyhow!("{e}"))
}

fn load() -> Result<Vec<Tram>> {
    let list: Fleet = assets::load_json("bim/flotte.json")?;
    ensure!(list.format == 1, "Unbekanntes Format in bim/flotte.json");
    list.types
        .iter()
        .map(|name| {
            let car: Tram = assets::load_json(name)?;
            car.verify()
                .with_context(|| format!("Ungültige Anschlüsse in {name}"))?;
            Ok(car)
        })
        .collect()
}

pub fn validate() -> Result<()> {
    fleet().map(|_| ())
}

fn tram(kind: usize) -> &'static Tram {
    &fleet().expect("geprüftes Fahrzeugpaket")[kind]
}

pub fn length(kind: usize) -> f32 {
    tram(kind).length
}

pub fn doors(kind: usize) -> &'static [f32] {
    &tram(kind).doors
}

/// Position jedes Radpaares für die zeitlich versetzten Weichengeräusche.
pub(crate) fn axles(kind: usize) -> Vec<f32> {
    let t = tram(kind);
    let half = t.axle_spacing * 0.5;
    let mut wheels = Vec::new();
    for &d in &t.bogies {
        wheels.push(d - half);
        if half > 0. {
            wheels.push(d + half);
        }
    }
    wheels
}

/// Äußerer Einstieg an der rechten Fahrzeugseite und Richtung des Wagenkastens.
pub fn door_frame(r: &Route, kind: usize, s: f32, i: usize) -> (Vec2, Vec2) {
    let t = tram(kind);
    let z = t.doors[i];
    let section = t
        .sections
        .iter()
        .find(|p| p.contains(z))
        .expect("geprüfte Tür");
    let transform = section.pose(&|d| r.frame(s - d).0);
    let point = transform.transform_point3(Vec3::new(t.half_width, 0., z));
    (Vec2::new(point.x, point.z), direction(transform))
}

fn direction(pose: Mat4) -> Vec2 {
    -Vec2::new(pose.z_axis.x, pose.z_axis.z)
}

pub fn forward(r: &Route, kind: usize, s: f32) -> Vec2 {
    direction(tram(kind).sections[0].pose(&|d| r.frame(s - d).0))
}

pub fn eye(r: &Route, kind: usize, s: f32) -> Vec3 {
    let t = tram(kind);
    t.sections[0]
        .pose(&|d| r.frame(s - d).0)
        .transform_point3(t.eye)
}

pub fn draw(m: &mut Mesh, r: &Route, kind: usize, s: f32, door: f32, cockpit: bool, speed: f32) {
    tram(kind).render(m, |d| r.frame(s - d).0, door.clamp(0., 1.), cockpit, speed);
}

/// Auf dem Gegengleis fährt die Garnitur in Richtung kleinerer Streckenmeter.
pub(crate) fn opposing(m: &mut Mesh, r: &Route, kind: usize, s: f32, between: f32, _speed: f32) {
    tram(kind).exterior(
        m,
        |d| {
            let (p, f) = r.frame(s + d);
            p - f.perp() * between
        },
        0.,
        true,
    );
}

fn frame(a: Vec2, b: Vec2, center: f32) -> Mat4 {
    let front = (a - b).normalize_or(Vec2::NEG_Y);
    Mat4::from_cols(
        xyz(front.perp(), 0.).extend(0.),
        Vec3::Y.extend(0.),
        xyz(-front, 0.).extend(0.),
        xyz((a + b) * 0.5 + center * front, 0.).extend(1.),
    )
}

impl Section {
    fn contains(&self, z: f32) -> bool {
        self.start < z && z < self.end
    }

    fn pose(&self, track: &impl Fn(f32) -> Vec2) -> Mat4 {
        let [a, b] = self.guides;
        frame(track(a), track(b), (a + b) * 0.5)
    }
}

impl Tram {
    fn verify(&self) -> Result<()> {
        ensure!(
            !self.sections.is_empty() && self.connections.len() + 1 == self.sections.len(),
            "Gelenk oder Wagenkasten fehlt"
        );
        ensure!(
            self.length > 0.
                && self.half_width > 0.
                && self.sections[0].start == 0.
                && self.sections.last().is_some_and(|s| s.end == self.length)
                && self.sections.windows(2).all(|s| s[0].end < s[1].start)
                && self.sections.iter().all(|s| s.start < s.end
                    && s.guides[0] < s.guides[1]
                    && s.guides[0] >= 0.
                    && s.guides[1] <= self.length),
            "Unplausible Länge, Breite oder Führungspunkte"
        );
        ensure!(
            !self.bogies.is_empty()
                && self.axle_spacing >= 0.
                && self
                    .bogies
                    .windows(2)
                    .all(|d| d[1] - d[0] > self.axle_spacing)
                && self
                    .bogies
                    .iter()
                    .all(|&d| d > self.axle_spacing * 0.5
                        && d + self.axle_spacing * 0.5 < self.length),
            "Ungültige Fahrwerke"
        );
        ensure!(
            !self.doors.is_empty()
                && self
                    .doors
                    .windows(2)
                    .all(|d| d[1] - d[0] >= 2. * self.door.travel)
                && self.doors.iter().all(|&z| self
                    .sections
                    .iter()
                    .any(|s| s.start + self.door.travel <= z && z + self.door.travel <= s.end))
                && self.door.travel > 0.
                && self.door.lift >= 0.,
            "Tür ohne eindeutigen Anschluss"
        );
        ensure!(
            self.sections[0].contains(self.eye.z)
                && self.eye.x.abs() < self.half_width
                && self.eye.y > 0.
                && (self.dial.is_some() || self.digital.is_some())
                && self.dial.as_ref().is_none_or(|d| d.axis.is_normalized()),
            "Sitzposition oder Tachometer ungültig"
        );
        ensure!(
            self.connections
                .iter()
                .flat_map(|m| &m.vertices)
                .all(|v| (0.0..=1.0).contains(&v.position[2])),
            "Gelenk außerhalb des Anschlussbereichs"
        );
        Ok(())
    }

    fn render(&self, m: &mut Mesh, track: impl Fn(f32) -> Vec2, open: f32, cab: bool, speed: f32) {
        if cab {
            self.dashboard(m, self.sections[0].pose(&track), open, speed);
            return;
        }
        self.exterior(m, track, open, false);
    }

    fn exterior(&self, m: &mut Mesh, track: impl Fn(f32) -> Vec2, open: f32, returning: bool) {
        let eye = m.view.as_ref().map(|view| view.eye).or(m.detail_eye);
        let mut previous = Mat4::IDENTITY;
        for (i, section) in self.sections.iter().enumerate() {
            let pose = section.pose(&track);
            // Nur bei der mobilen Hauptkamera ohne Schattenpass. Die
            // Schienenköpfe liegen höher und bleiben durchgehend sichtbar.
            if m.view.is_some() {
                let ground = |x, z| pose.transform_point3(Vec3::new(x, 0.046, z));
                let a = section.start + if i == 0 { 0.15 } else { -0.12 };
                let b = section.end
                    + if i + 1 == self.sections.len() {
                        -0.15
                    } else {
                        0.12
                    };
                let w = self.half_width + 0.085;
                m.quad(
                    ground(-w, a),
                    ground(-w, b),
                    ground(w, b),
                    ground(w, a),
                    0x0e262831,
                );
            }
            let center =
                pose.transform_point3(Vec3::new(0., 1.6, (section.start + section.end) * 0.5));
            let small = returning
                && eye.is_some_and(|p| {
                    p.distance_squared(center)
                        > if m.view.is_some() {
                            22. * 22.
                        } else {
                            45. * 45.
                        }
                });
            if let Some(model) = section.distant.as_ref().filter(|_| small) {
                model.place(m, pose);
            } else {
                section.shell.place(m, pose);
                for &d in &self.doors {
                    if section.contains(d) {
                        self.door.place(m, pose, self.half_width, d, open);
                    }
                }
            }
            if let Some(signs) = &section.destination {
                signs[usize::from(returning)].place(m, pose);
            }
            if i > 0 {
                let front = pose * Mat4::from_translation(Vec3::Z * section.start);
                connect(m, &self.connections[i - 1], previous, front);
            }
            previous = pose * Mat4::from_translation(Vec3::Z * section.end);
        }
        let half = (self.axle_spacing * 0.5).max(0.10);
        for &d in &self.bogies {
            let pose = frame(track(d - half), track(d + half), 0.);
            self.bogie.place(m, pose);
        }
    }

    fn dashboard(&self, m: &mut Mesh, pose: Mat4, open: f32, speed: f32) {
        self.cab.place(m, pose);
        self.lamp.place_tinted(m, pose, |color| {
            if open > 0.01 {
                self.door_open_color
            } else {
                color
            }
        });
        let kmh = (speed.abs() * 3.6).min(99.);
        if let Some(d) = &self.dial {
            let rotation = Mat4::from_axis_angle(d.axis, kmh * d.radians_per_kmh);
            d.pointer.place(
                m,
                pose * Mat4::from_translation(d.pivot)
                    * rotation
                    * Mat4::from_translation(-d.pivot),
            );
        }
        if let Some(d) = &self.digital {
            let value = kmh.round() as usize;
            d.digits[value / 10].place(m, pose);
            d.digits[value % 10].place(m, pose * Mat4::from_translation(d.step));
        }
    }
}

impl Door {
    fn place(&self, m: &mut Mesh, pose: Mat4, x: f32, z: f32, open: f32) {
        for (leaf, side) in self.leaves.iter().zip([-1., 1.]) {
            let lift = self.lift * (open * 5.).min(1.);
            let slide = self.travel * side * open;
            let turn = Mat4::from_rotation_y(self.swing * side * open);
            let origin = Vec3::new(x + lift, 0., z + slide);
            leaf.place(m, pose * Mat4::from_translation(origin) * turn);
        }
    }
}

/// Z ist hier der Interpolationsfaktor zwischen den beiden Stirnflächen.
/// So strecken sich die Falten außen am Bogen und stauchen sich innen.
fn connect(m: &mut Mesh, model: &Model, a: Mat4, b: Mat4) {
    m.vertices.extend(model.vertices.iter().map(|v| {
        let [x, y, t] = v.position;
        let p = Vec3::new(x, y, 0.);
        let n = Vec3::from(v.normal);
        let mut result = *v;
        result.position = a
            .transform_point3(p)
            .lerp(b.transform_point3(p), t)
            .to_array();
        result.normal = a
            .transform_vector3(n)
            .lerp(b.transform_vector3(n), t)
            .normalize_or_zero()
            .to_array();
        result
    }));
}

#[cfg(test)]
mod tests;
