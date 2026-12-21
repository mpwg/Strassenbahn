// SPDX-License-Identifier: AGPL-3.0-or-later
use crate::{
    mesh::{Mesh, xyz},
    route::Route,
};

pub(super) fn build(m: &mut Mesh, route: &Route, replaced: &[usize]) {
    for (i, h) in route.buildings.iter().enumerate() {
        if replaced.binary_search(&i).is_ok() {
            continue;
        }
        let mut points = Vec::with_capacity(h.base.len() * 2);
        for (&a, &b) in h.base.iter().zip(h.base.iter().cycle().skip(1)) {
            points.extend([a.x as f64, a.y as f64]);
            m.facade(
                xyz(a, -0.1),
                xyz(b, -0.1),
                h.height + 0.1,
                (a.distance(b) / 3.2).round().max(1.),
                h.storeys().into(),
                0xe2d6c6,
            );
        }
        if let Ok(indices) = earcutr::earcut(&points, &[], 2) {
            for ids in indices.as_chunks::<3>().0 {
                let [a, b, c] = ids.map(|i| xyz(h.base[i], h.height));
                m.tri(a, b, c, 0x716463);
            }
        }
    }
}
