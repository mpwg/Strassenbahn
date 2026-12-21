// SPDX-License-Identifier: AGPL-3.0-or-later
//! Fußwege und Gegenverkehr folgen der Spielzeit, auch nach einer Pause.
use super::*;
use crate::rig::{Carry, Gesture};
use serde::Deserialize;

#[derive(Deserialize)]
struct Wege {
    wege: Vec<[Vec2; 2]>,
    parkend: Vec<[Vec2; 2]>,
}
#[derive(Deserialize)]
struct Fahrplan {
    v: f32,
    a: f32,
    halt: f32,
    versatz: f32,
    folge: f32,
    vorlauf: f32,
    wagen: Vec<usize>,
}
#[derive(Deserialize)]
struct Gleis {
    between: f32,
}

pub(super) struct Alltag {
    stadt: Wege,
    fahrplan: Fahrplan,
    gleis: Gleis,
}

// Die Schrittphase läuft mit der zurückgelegten Strecke. Am Ende des
// Gehwegs bleibt die Person kurz stehen und dreht sich über die Schulter.
fn walk(a: Vec2, b: Vec2, t: f32, seed: f32) -> (Vec2, Vec2, Option<f32>) {
    let len = a.distance(b);
    let speed = 1.12 + 0.53 * seed;
    let duration = len / speed;
    let half = duration + 2.8;
    let phase = (t + 2. * half * seed).rem_euclid(2. * half);
    let step = phase % half;
    let dist = (step * speed).min(len);
    let (a, b) = if phase < half { (a, b) } else { (b, a) };
    let u = ((step - duration - 0.8) / 1.2).clamp(0., 1.);
    let f = (b - a) / len;
    let dir = Vec2::from_angle(std::f32::consts::PI * u * u * (3. - 2. * u)).rotate(f);
    (a + f * dist, dir, (step < duration).then_some(dist))
}

pub(super) fn gesture(id: usize, clock: f32, waiting: bool) -> (Carry, Gesture) {
    let mut gesture = Gesture::default();
    let carry = match id % 9 {
        1 | 6 => Carry::Bag,
        2 => Carry::Case,
        4 if waiting => Carry::Book,
        5 if waiting => {
            gesture.phone = 1.;
            Carry::None
        }
        _ => Carry::None,
    };
    if waiting {
        gesture.glance = (clock * 0.91 + id as f32 * 0.58).sin().max(0.).powi(3);
    }
    (carry, gesture)
}

impl Alltag {
    pub(super) fn load() -> Result<Self> {
        let fahrplan: Fahrplan = assets::load_json("bahn/gegenkurse.json")?;
        ensure!(
            fahrplan.folge > 30.
                && fahrplan.a > 0.
                && fahrplan.v > 0.
                && !fahrplan.wagen.is_empty()
                && fahrplan.wagen.iter().all(|&k| k < 4),
            "Ungültiger Gegenverkehr"
        );
        Ok(Self {
            stadt: assets::load_json("bahn/alltag.json")?,
            fahrplan,
            gleis: assets::load_json("bahn/profil.json")?,
        })
    }

    // Geschlossenes Geschwindigkeitsprofil mit konstanten Rampen, auch für
    // kurze Abschnitte. Ohne Integration über Frames laufen die Kurse synchron.
    fn course(&self, r: &Route, mut t: f32) -> Option<(f32, f32)> {
        if t < 0. {
            return None;
        }
        let plan = &self.fahrplan;
        let mut from = r.at.last()? + 168.;
        for to in r.at.iter().rev().map(|s| s - plan.versatz).chain([-180.]) {
            let distance = from - to;
            let v = plan.v.min((distance * plan.a).sqrt());
            let ramp = v / plan.a;
            let end = distance / v + ramp;
            let accelerate = |time| 0.5 * plan.a * time * time;
            if t < ramp {
                return Some((from - accelerate(t), plan.a * t));
            }
            if t < end - ramp {
                return Some((from - v * (t - 0.5 * ramp), v));
            }
            if t < end {
                return Some((to + accelerate(end - t), plan.a * (end - t)));
            }
            if t < end + plan.halt {
                return Some((to, 0.));
            }
            t -= end + plan.halt;
            from = to;
        }
        None
    }

    fn courses<'a>(
        &'a self,
        r: &'a Route,
        clock: f32,
    ) -> impl Iterator<Item = (usize, f32, f32)> + 'a {
        let plan = &self.fahrplan;
        let t = clock + plan.vorlauf;
        let latest = (t / plan.folge).floor() as usize;
        (0..=latest).rev().map_while(move |i| {
            let (s, v) = self.course(r, t - i as f32 * plan.folge)?;
            Some((plan.wagen[i % plan.wagen.len()], s, v))
        })
    }
    pub(super) fn traffic(&self, m: &mut Mesh, r: &Route, g: &Game, eye: Vec3) {
        for (kind, s, v) in self.courses(r, g.clock) {
            if (s - g.s).abs() > 227. {
                continue;
            }
            let p = xyz(r.frame(s + 16.).0, 1.9);
            if eye.distance_squared(p) > 193_f32.powi(2)
                || m.view
                    .as_ref()
                    .is_some_and(|view| !view.frustum.intersects(p, Vec3::splat(22.)))
            {
                continue;
            }
            let old = m.detail_eye.replace(eye);
            tram::opposing(m, r, kind, s, self.gleis.between, v);
            m.detail_eye = old;
        }
    }
}

impl StreetLife {
    pub(crate) fn oncoming(&self, r: &Route, g: &Game) -> Option<(f32, f32)> {
        self.alltag.courses(r, g.clock).find_map(|(kind, s, v)| {
            let center = s + 0.5 * tram::length(kind) - g.s;
            (center.abs() < 82.).then_some((center, v))
        })
    }

    pub(super) fn pavement(&self, m: &mut Mesh, eye: Vec3, clock: f32) {
        let reach = if m.view.is_some() { 55. } else { 94. };
        let center = Vec2::new(eye.x, eye.z);
        for (i, &[a, b]) in self.alltag.stadt.wege.iter().enumerate() {
            if center.distance_squared((a + b) * 0.5) > (reach + 34.) * (reach + 34.) {
                continue;
            }
            let seed = ((i * 197 + 31) % 317) as f32 / 317.;
            let (p, dir, distance) = walk(a, b, clock, seed);
            let base = xyz(p, -0.017);
            let range = eye.distance(base);
            if range > reach
                || m.view
                    .as_ref()
                    .is_some_and(|v| !v.frustum.intersects(base + Vec3::Y, Vec3::splat(1.3)))
            {
                continue;
            }
            let (carry, gesture) = gesture(i, clock, distance.is_none());
            self.people.draw(
                m,
                basis(base, dir),
                i,
                Motion {
                    clock: clock + seed * 9.,
                    distance,
                    range,
                    carry,
                    gesture,
                    ..Motion::default()
                },
            );
        }
        for (i, &[p, f]) in self.alltag.stadt.parkend.iter().enumerate() {
            let base = xyz(p, -0.023);
            let range = eye.distance(base);
            if range > reach
                || m.view
                    .as_ref()
                    .is_some_and(|v| !v.frustum.intersects(base, Vec3::splat(3.2)))
            {
                continue;
            }
            self.cars.draw(
                m,
                basis(base, f),
                i,
                Motion {
                    range,
                    ..Motion::default()
                },
            );
        }
    }
}

// Fahrzeuge eines Abschnitts fahren im selben Strom. Die Abweichung vom
// mittleren Abstand bleibt pro Fahrzeug unter einem Drittel der Lücke.
pub(super) fn verkehr(
    t: f32,
    length: f32,
    count: usize,
    lane: usize,
    i: usize,
) -> (f32, f32, usize) {
    let scramble = |key: usize| {
        let v = (key as u32).wrapping_mul(0x9e3779b9);
        (v ^ (v >> 16)).wrapping_mul(0x85ebca6b)
    };
    let seed = scramble(43 * lane + i + 17);
    let wave = (lane as f32 * 2.371).sin();
    // Integrierte weiche Geschwindigkeitsänderung des gesamten Pulks.
    let travel = t * (9.6 + 1.6 * wave) + 4. * ((0.31 * t + wave).sin() - wave.sin());
    let phase = 0.2 + 0.6 * ((seed & 1023) as f32 / 1023.);
    let u = (travel + length * (i as f32 + phase) / count as f32).rem_euclid(length);
    (u, travel, (seed >> 10) as usize)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn gegenkurse_halten_ohne_spruenge() {
        let r = Route::load().unwrap();
        let data = Alltag::load().unwrap();
        let mut last = data.course(&r, 0.).unwrap().0;
        let mut stops = vec![false; r.at.len()];
        for tick in 1..9000 {
            let Some((s, v)) = data.course(&r, tick as f32 * 0.1) else {
                break;
            };
            assert!((0. ..=1.4).contains(&(last - s)), "Position {last} → {s}");
            last = s;
            if v == 0. {
                for (i, &stop) in r.at.iter().enumerate() {
                    stops[i] |= (s - stop + data.fahrplan.versatz).abs() < 0.05;
                }
            }
        }
        assert!(stops.iter().all(|&x| x));
        assert!(last < -100.);
        assert!(data.course(&r, -0.1).is_none());
    }
    #[test]
    fn gehende_bleiben_auf_dem_weg_und_drehen_weich_um() {
        let [a, b] = [Vec2::ZERO, Vec2::X * 28.];
        let mut last = a;
        for i in 0..800 {
            let (p, f, _) = walk(a, b, i as f32 * 0.08, 0.);
            assert!((0. ..=28.).contains(&p.x));
            assert!(f.is_normalized());
            assert!(last.distance(p) < 0.1);
            last = p;
        }
    }
}

#[cfg(test)]
#[test]
fn autos_bleiben_auch_in_einer_kolonne_auf_abstand() {
    for number in 2..40 {
        let mut gaps = Vec::new();
        let length = 30. * number as f32;
        for i in 0..number {
            let at = |j| verkehr(0., length, number, 5, j).0;
            let gap = (at((i + 1) % number) - at(i)).rem_euclid(length);
            assert!((10. ..=50.).contains(&gap));
            gaps.push(gap);
        }
        if number > 4 {
            assert!(gaps.windows(2).any(|x| (x[1] - x[0]).abs() > 2.));
        }
    }
}
