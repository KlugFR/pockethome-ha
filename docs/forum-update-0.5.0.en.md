# Forum reply (same thread), announcing v0.5.0

**Update: v0.5.0 is out**

Release: https://github.com/KlugFR/pockethome-ha/releases/tag/v0.5.0

What changed since the first post:
- **Home Assistant 2026.11 or newer is now required.** The `climate` entities use attributes that don't exist before 2026.11 and fail to load on 2026.10.
- **Read-only support for HD radiator valve heads** (valve opening, heat request, temperature, program, battery). Contributed by erotel, who has them: he tested it over USB and on a simulated central unit, I have no heads to test with. Nothing is ever written to a head.
- **Fixed: installations with more than 8 elements** lost thermostats (receivers count as elements too), and units with fewer than 8 failed to set up. Also from erotel, with unit tests.
- **The central unit's cache can be hours out of date** (heating state, temperature), which made the energy estimate wrong. The integration now reads each reachable thermostat by radio every 10 min. This costs thermostat battery, so expect shorter battery life.
- The thermostats card has a total row "house + extra" (for example a Shelly energy sensor).
- The protocol notes are now in English too (`docs/protocol.md` in the repository), with erotel's findings on the HD heads, the last-contact timestamp and the USB port.

Still untested on my side: PH-BP7-V thermostats (underfloor heating). If you have one, I'd love a read-only dump of its element record.

Feedback welcome: https://github.com/KlugFR/pockethome-ha

*(Written with help from Claude.)*
