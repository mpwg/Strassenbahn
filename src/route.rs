// SPDX-License-Identifier: AGPL-3.0-or-later
use crate::assets;
use anyhow::{Result, ensure};
use glam::Vec2;
use serde::Deserialize;

#[derive(Deserialize)]
pub struct RoofSurvey {
    /// Kartenkoordinaten X/Z und Höhe über der Traufe.
    pub vertices: Vec<glam::Vec3>,
    pub panels: Vec<[usize; 3]>,
    pub sides: Vec<[usize; 2]>,
}

#[derive(Deserialize)]
pub struct Building {
    pub base: Vec<Vec2>,
    pub height: f32,
    pub roof: f32,
    pub gable: Option<usize>,
    pub survey: Option<RoofSurvey>,
    #[serde(default)]
    pub residential: bool,
    #[serde(default)]
    pub balconies: bool,
    #[serde(default)]
    pub retail: bool,
    #[serde(default)]
    year: u16,
    #[serde(default)]
    floors: u8,
    #[serde(default)]
    modern: Option<bool>,
}
#[derive(Deserialize)]
pub struct Route {
    pub switches: Vec<f32>,
    pub stops: Vec<Vec2>,
    #[serde(default)]
    pub names: Vec<String>,
    pub curbs: Vec<[Vec2; 2]>,
    pub road: Vec<[Vec2; 3]>,
    pub buildings: Vec<Building>,
    pub trees: Vec<Vec2>,
    pub route: Vec<Vec2>,
    #[serde(skip)]
    pub at: Vec<f32>,
    #[serde(skip)]
    distances: Vec<f32>,
}
impl Building {
    pub fn storeys(&self) -> u8 {
        let n = if self.floors > 0 {
            self.floors
        } else {
            (self.height / if self.modern_style() { 3.05 } else { 3.65 }).round() as u8
        };
        n.clamp(1, ((self.height / 2.5) as u8).max(1))
    }
    pub fn modern_style(&self) -> bool {
        self.modern.unwrap_or_default() || self.year > 1945
    }
    pub fn has_period(&self) -> bool {
        self.modern.is_some() || self.year > 0
    }
}
impl Route {
    pub fn load() -> Result<Self> {
        let path = assets::route_path()?;
        let mut v: Self = assets::load_json(&path)?;
        ensure!(
            v.route.len() > 1 && v.route.windows(2).all(|p| p[0].distance_squared(p[1]) > 0.),
            "Fehlerhafte Fahrlinie in {path}"
        );
        for roof in v.buildings.iter().filter_map(|h| h.survey.as_ref()) {
            ensure!(
                !roof.panels.is_empty()
                    && roof
                        .panels
                        .iter()
                        .flatten()
                        .chain(roof.sides.iter().flatten())
                        .all(|&i| i < roof.vertices.len())
                    && roof.vertices.iter().all(|v| v.is_finite() && v.y >= 0.),
                "Ungültiges Dachnetz in {path}"
            );
        }
        v.distances.push(0.);
        for points in v.route.windows(2) {
            v.distances
                .push(v.distances.last().unwrap() + points[0].distance(points[1]));
        }
        v.at = v.stops.iter().map(|&p| v.project(p).0).collect();
        ensure!(
            v.names.len() == 10
                && v.at.len() == 10
                && v.at.windows(2).all(|p| p[0] < p[1])
                && v.switches.len() == 6
                && v.switches.windows(2).all(|p| p[0] < p[1])
                && v.switches[0] > v.at[0]
                && v.switches[5] < v.at[9],
            "Ungültige Halte oder Weichen in {path}"
        );
        Ok(v)
    }
    /// Beschränke den Kameraschwenk bis knapp vor die erste Hauswand.
    pub fn clear_view(&self, origin: Vec2, eye: Vec2) -> f32 {
        let ray = eye - origin;
        let mut reach = 1.;
        // Die Umrisse enthalten weder Gesimse noch vorspringende Fassadenteile.
        let margin = 3.0 / ray.length().max(0.01);
        for h in &self.buildings {
            if h.height < 3. {
                continue;
            }
            for (&a, &b) in h.base.iter().zip(h.base.iter().cycle().skip(1)) {
                let edge = b - a;
                let denominator = ray.perp_dot(edge);
                if denominator.abs() < 1e-6 {
                    continue;
                }
                let t = (a - origin).perp_dot(edge) / denominator;
                if t > 0.
                    && t - margin < reach
                    && (0.0..=1.).contains(&((a - origin).perp_dot(ray) / denominator))
                {
                    reach = (t - margin).max(0.);
                }
            }
        }
        reach
    }

    /// Position und Fahrtrichtung in einer Entfernung ab Kartenbeginn.
    pub fn frame(&self, s: f32) -> (Vec2, Vec2) {
        let i = self
            .distances
            .partition_point(|d| *d <= s)
            .clamp(1, self.route.len() - 1);
        let a = self.route[i - 1];
        let f = (self.route[i] - a).normalize();
        (a + f * (s - self.distances[i - 1]), f)
    }

    /// Abstand bis sich die Fahrtrichtung um rund 2,6° ändert.
    pub fn next_curve(&self, s: f32, range: f32) -> Option<f32> {
        let (_, heading) = self.frame(s);
        let start = self.distances.partition_point(|&d| d <= s);
        for i in start..self.route.len() - 1 {
            let ahead = self.distances[i] - s;
            if ahead > range {
                break;
            }
            let tangent = (self.route[i + 1] - self.route[i]).normalize();
            if heading.dot(tangent) < 0.999 {
                return Some(ahead);
            }
        }
        None
    }

    /// Strecke bis zum nächsten Lotfußpunkt und Abstand nach rechts.
    pub fn project(&self, p: Vec2) -> (f32, f32) {
        let mut best = f32::INFINITY;
        let mut result = (0., 0.);
        for (pair, &s) in self.route.windows(2).zip(&self.distances) {
            let axis = pair[1] - pair[0];
            let t = ((p - pair[0]).dot(axis) / axis.length_squared()).clamp(0., 1.);
            let d = p - (pair[0] + t * axis);
            if d.length_squared() < best {
                best = d.length_squared();
                let len = axis.length();
                result = (s + t * len, d.dot(axis.perp()) / len);
            }
        }
        result
    }
}
