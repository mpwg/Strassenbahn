// SPDX-License-Identifier: AGPL-3.0-or-later
use crate::route::Route;
use glam::Vec2;
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Direction {
    Left,
    Straight,
    Right,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Decision {
    Pending,
    Player,
    Auto,
}
#[derive(Clone, Copy, Default)]
pub struct Input {
    pub throttle: f32,
    pub brake: f32,
    pub manual: bool,
    pub door: bool,
    pub assist: bool,
    pub turn: Option<Direction>,
}
#[derive(Default)]
pub struct Event {
    pub next: Option<usize>,
    pub switch: bool,
}
pub struct StopZone {
    pub center: Vec2,
    pub forward: Vec2,
}
impl StopZone {
    pub const HALF_LENGTH: f32 = 6.;
    pub const HALF_WIDTH: f32 = 1.48;
}
pub struct Game {
    pub s: f32,
    pub speed: f32,
    pub next: usize,
    pub finished: bool,
    pub decisions: Vec<Decision>,
    pub served: usize,
    pub score: u32,
    pub combo: u32,
    pub best: u32,
    pub notice: String,
    pub notice_time: f32,
    pub exchange: Option<f32>,
    pub clock: f32,
    reverse: f32,
}
impl Game {
    pub fn new(r: &Route) -> Self {
        Self {
            s: r.at[0],
            speed: 0.,
            next: 0,
            finished: false,
            decisions: vec![Decision::Pending; r.switches.len()],
            served: 0,
            score: 0,
            combo: 0,
            best: 0,
            notice: String::new(),
            notice_time: 0.,
            exchange: None,
            clock: 0.,
            reverse: 0.,
        }
    }
    pub const READY: f32 = 3.0;
    pub const END: f32 = 3.85;
    pub const SIGNAL: f32 = 96.;
    pub fn door(&self) -> f32 {
        self.exchange.map_or(0., |t| {
            (t.min(Self::END - t) / (Self::END - Self::READY)).clamp(0., 1.)
        })
    }
    pub fn dist(&self, r: &Route) -> f32 {
        r.at[self.next] - self.s
    }
    pub fn zone(&self, r: &Route) -> StopZone {
        let (center, forward) = r.frame(r.at[self.next]);
        StopZone { center, forward }
    }
    pub fn inside(&self, r: &Route) -> bool {
        self.dist(r).abs() <= StopZone::HALF_LENGTH
    }
    pub fn upcoming(&self, r: &Route) -> Option<(usize, Direction, f32)> {
        let i = self
            .decisions
            .iter()
            .position(|v| *v == Decision::Pending)?;
        let d = r.switches[i] - self.s;
        (d <= Self::SIGNAL).then_some((i, Self::required(i), d))
    }
    pub fn required(i: usize) -> Direction {
        use Direction::*;
        [Right, Straight, Straight, Right, Right, Left][i]
    }
    pub fn notify(&mut self, text: impl Into<String>) {
        self.notice = text.into();
        self.notice_time = 2.2;
    }
    fn award(&mut self, base: u32, label: &str) {
        let plus = base + 25 * self.combo;
        self.combo += 1;
        self.best = self.best.max(self.combo);
        self.score += plus;
        self.notify(format!("{label}  +{plus}"))
    }
    pub fn step(&mut self, r: &Route, key: Input, dt: f32) -> Event {
        let mut ev = Event::default();
        if self.finished {
            return ev;
        }
        let dt = dt.clamp(0., 0.1);
        self.clock += dt;
        self.notice_time -= dt;
        if let Some((i, direction, left)) = self.upcoming(r)
            && let Some(chosen) = key.turn
            && left > 3.
        {
            if chosen == direction {
                self.decisions[i] = Decision::Player;
                self.award(150, "Weiche");
            } else {
                self.notify("Andere Richtung");
            }
        }
        if self.exchange.is_none()
            && self.inside(r)
            && self.speed.abs() < 0.08
            && (!key.manual || key.door)
        {
            self.exchange = Some(0.);
            self.speed = 0.;
            self.reverse = 0.;
        }
        if let Some(t) = self.exchange {
            // Im Handbetrieb wartet das Spiel nach dem Einsteigen auf einen neuen Tastendruck.
            let t = if key.manual && t <= Self::READY && (t < Self::READY || !key.door) {
                (t + dt).min(Self::READY)
            } else {
                t + dt
            };
            self.exchange = Some(t);
            if t >= Self::END {
                self.exchange = None;
                self.served += 1;
                if self.next > 0 {
                    let error = self.dist(r).abs();
                    self.award(
                        200 - (error * 25.).round().min(125.) as u32,
                        if error < 0.7 {
                            "Perfekter Halt"
                        } else {
                            "Halt"
                        },
                    );
                }
                if self.next == r.at.len() - 1 {
                    self.finished = true;
                } else {
                    self.next += 1;
                    ev.next = Some(self.next);
                }
            }
            return ev;
        }
        if self.next == 0 {
            return ev;
        }
        let old = self.s;
        let d = self.dist(r);
        let end = self.next == r.at.len() - 1;
        if d < -StopZone::HALF_LENGTH && self.speed <= 0.01 && key.brake > 0.3 {
            self.reverse += dt;
            if self.reverse > 0.45 {
                self.speed = (self.speed - 3. * dt).max(-3.);
            }
        } else if self.speed < 0. {
            self.speed = 0.;
            self.reverse = 0.;
        } else {
            self.reverse = 0.;
            let accel = key.throttle * 2.35 - 0.09 - self.speed * 0.026;
            self.speed = (self.speed
                + dt * if key.brake > 0.01 {
                    -4.1 * key.brake
                } else {
                    accel
                })
            .clamp(0., 16.7);
            if key.assist {
                let limit = (5.4 * d.max(0.)).sqrt();
                self.speed = self.speed.min(limit);
                if (0.0..0.1).contains(&d) {
                    self.s = r.at[self.next];
                    self.speed = 0.;
                }
            }
        }
        self.s += self.speed * dt;
        if end && self.dist(r) < -5.95 {
            self.s = r.at[self.next] + 5.95;
            self.speed = 0.;
        }
        if !end && self.dist(r) < -30. {
            self.notify(format!("{} verpasst", r.names[self.next]));
            self.next += 1;
            self.combo = 0;
            ev.next = Some(self.next);
        }
        for (i, &at) in r.switches.iter().enumerate() {
            if self.decisions[i] == Decision::Pending && self.s >= at - 3. {
                self.decisions[i] = Decision::Auto;
                self.notify("Weiche automatisch gestellt");
            }
            ev.switch |= old < at && self.s >= at;
        }
        ev
    }
}
