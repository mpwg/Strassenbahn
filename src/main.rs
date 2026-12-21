// SPDX-License-Identifier: AGPL-3.0-or-later
fn main() -> anyhow::Result<()> {
    if std::env::args().nth(1).as_deref() == Some("--bilder") {
        return strassenbahn::app::pictures(
            &std::env::args()
                .nth(2)
                .unwrap_or_else(|| "aufnahmen".into()),
        );
    }
    strassenbahn::assets::validate()
}
