# PH-CJ39 local protocol (TCP 4000): observed

(Français : [protocole.fr.md](protocole.fr.md))

Source: captures `pockethome.pcap` and `pockethome2.pcap` of the EOB PocketHome app (macOS), then read-only replay with `ph_probe.py`. **Unrelated to the CJ37 spec** (`PH protokol_v_01.xlsx`): the frames of that spec are ignored by the CJ39.

Confidence level: ✅ checked against the app · 🟡 deduced from the captures · ❓ unknown.

## Transport
- TCP, port **4000**, no authentication and no encryption ✅. The app opens **one connection per request**.
- LOCAL IP mode only. The central unit sometimes ignores a request: retry on a new connection.

## Frame (TLV, big-endian)
`tag(2) length(2) value`
- Reply: bit 15 of the tag is set for simple tags (`378c` → `b78c`), and `0x4000` is added to the length. A tag already at `0x8000` stays the same 🟡.
- Grouped request: `7fff` + length + chained TLVs. Reply: `ffff` + `0x4000|length` + TLVs 🟡.

## Read requests
| Request | Reply |
|---|---|
| `378c 0000` | name of the central unit, ASCII (`PHWIFI_000481`) ✅ |
| `3716 0000` | `IP,mask,gateway` in ASCII ✅ |
| `b781 0000` | string `ns-ios` 🟡 |
| `803d 0002 AA BB` | element list: `(code, address)` pairs from index AA to index BB **inclusive**, over all elements (receivers included) ✅ |
| `8033 0001 NN` | name of room NN (1 to 6 seen) 🟡 |
| `8050 0004 <code> <x> <adr> <mode>` | record of an element (see below) |
| `800d 0001 NN` | program NN (1 to 22) |
| `0037 0000` | change counter (always 0 here) ❓ |

**`803d` range** (found by a contributor, GitHub issue #2): if BB is past the end of the list, the unit rejects the whole request with `37dd 4002 803d`. Asking for `00 07` therefore returns only the first 8 elements on a larger list, and is rejected on a list shorter than 8. The client reads one index at a time until the unit rejects it.

**Pitfall (seen on 17 Nov. at 11:13)**: a read in mode `00` can return the record of *another* room (address 1 requested, room 7 received). **Always check `v[0:3]`** (code, `15`, address) against the requested key, and read again otherwise.

`8050` modes: `00` read ✅ · `04` forced refresh, queries the thermostat by radio ✅ · `01`: inconsistent results, avoid.
Key `63 15 <adr>` for a room (adr 1 to 7), `54 09 01` for `PK 1`.

## Room record (`8050`, 37-byte value)
| Offset | Content |
|---|---|
| 0-1 | `63 15` (element code `c` = PH-S75 in the spec) |
| 2 | room address (1 to 7) |
| 3 | **program number** ✅ (checked on all 7 rooms) |
| 10 | state S1: bit 0 = output active ✅, bit 7 = out of network (communication error) ✅ |
| 11 | whole temperature in °C ✅ (bit 7 = negative 🟡) |
| 12 | bits 0-3 = tenths ✅; bit 7 = **low battery** ✅ (red in the app; green if 0; no level in %) |
| 17-32 | room name, ASCII on 16 bytes ✅ |
| 33 | repeat of the room address |
| 34-35 | **last contact with the device** 🟡 (contributor erotel, matches the app's export on his unit): 16 bits big-endian = 5 bits day of month, 5 bits hour, 6 bits minute. `8a6a` = the 17th, 09:42; `8ad0` = the 17th, 11:16. In our captures: `8a` then `d0` for connected rooms, `d4` for the 2 unreachable ones |
| 36 | **radio link quality**, lower = better 🟡: WC 46 (5/5), Cuisine 59 (3-4/5), Disque 61 (2/5), Miam 63 (2/5), Dressing 69 (1/5). Exact thresholds of the bars ❓ |
| 4-5 | `v[4]`: flags (bit 0 auto, bit 3 non-priority); `v[5]`: setpoint in half-degrees ✅ |

Validated temperature: Cuisine 21.9 → 22.0 after a refresh, identical to the app. Petite chambre and Lit read 0.0 with `S1 = 0x80`: probably unreachable.

Firmware 11.19 records are 39 bytes (two more bytes at the end, meaning unknown ❓); the client accepts them.

## Rooms (address → name → program)
1 Cuisine → 2 · 2 Dressing → 4 · 3 Petite chambre → 4 · 4 Disque → 2 · 5 Lit → 4 · 6 WC → 1 · 7 Miam → 2.

## HD radiator valve head (code `48`) 🟡
Found by erotel (GitHub issue #2) on a PH-CJ39 with 5 HD heads and one boiler receiver, firmware 11.17 and 11.19. Writing the program (and setpoint) is now implemented and verified on 11.17 (see below). Key `48 06 <adr>`; `8050 0004 48 06 <adr> 00` reads the cache, mode `04` (radio refresh) also works and took about 2 s. It is the same 37-byte record as a room, with these differences:

| Offset | Content |
|---|---|
| 8 | bit 1 = the head is requesting heat (seen set on heads open at 100 %, clear at 0, 9 and 30 %) |
| 10 | **valve opening in %**, not an output bit (checked against the app on 5 heads) |

Program, setpoint, temperature, low battery and name are at the same offsets as for a room. Examples (names replaced), 21.6 °C with setpoint 21.5 and the valve at 9 %, then 18.7 °C with the valve at 100 % and a heat request:
```
48060103012b80000000091506802600 00 524f4f4d312020202020202020202020 0182752c
48060103012b80000200641207802600 00 524f4f4d312020202020202020202020 0183172b
```
How a head out of range is marked is unknown ❓.

Byte 1 is the "kind", and it follows the icon chosen in the PH app: `06` by default, `07` seen on an HD23 switched to the LCD icon. The record is otherwise identical, and the unit answers the `48 06 <adr>` read whatever the kind, so a head is read (and written) by its code `48` alone, regardless of kind. Confirmed live on 11.19 (read and program write on a kind-`07` head), issue #5.

Write `0050` (like a room, but key `48 06 <adr>` and the mode byte always `02`, as a head has no "off" flag): `48 <kind> <adr> | 01 | program | 02 | setpoint×2 | 00 00 00 00 00 | name(16) | v[33] v[14]`. Verified on firmware 11.17 (program and setpoint changes, read back byte by byte: only the intended byte and the contact timestamp change, reversible). The write echoes the head's own kind byte back instead of forcing `06`, so a program change doesn't reset an HD23's LCD icon — confirmed on 11.19, the unit accepts a `48 07` write (issue #5).

On firmware 11.19 a bare program change is stored in the central but the head keeps the old setpoint until the next schedule step (reported in issue #5, confirmed over USB: the program byte updates at once, the setpoint byte lags). The PH app avoids this by also writing the setpoint the new program dictates for the current time. So changing a head's program now reads that program (`800d`), computes the slot active now, and writes that setpoint together with the program — unless the caller gives an explicit setpoint. If the program cannot be read, the program is still written and the setpoint left unchanged (old behaviour).

## USB transport 🟡
Also from erotel: the unit's USB port is a standard serial device (CDC ACM, `/dev/ttyACM0` on Linux) that answers the same TLV frames. His unit stayed in SERVER mode, so the vendor cloud and the app keep working next to it (the TCP port 4000 needs LOCAL IP mode). About one request in ten got no reply, as over TCP; repeating it was enough. Not implemented in the integration.

## Programs (`800d`, 22 in total)
102-byte value: `NN` + 7 days (Monday first) × 6 slots × `(start, temperature)` + 1 flag byte + ASCII name on 16 bytes.
- Temperature = byte ÷ 2 ✅ (0x22 = 17 °C, 0x2a = 21, 0x30 = 24).
- **Start = 8 × hour + minutes ÷ 10** ✅ (8 cells of 10 min per hour, 6 of them used): `33` = 6:30, `39` = 7:10, `40` = 8:00, `bd` = 23:50. `bd` is the filler value of unused slots, the one the app proposes by default. (The "7.5 min step" rule noted earlier was a coincidence.)
- Filling convention of the app: `bd` with the temperature of the last used slot. Write and read-back checked on program 10 (17 Nov.). An unused slot is `bd` (+ a temperature with no effect). Factory programs (such as program 1) instead repeat the start byte of the last used slot in unused slots, so only strictly increasing starts count.
- A slot lasts until the start of the next one. Slots are stored in time order.
- Index 1 `19`, 2 `22`, 3 `18.5 - 21.5`, 4 `18`. Program 10 (`Test HA`) is used for tests.

Write: tag `000d`, length `0066`, the same 102-byte value ✅ (capture 4). The app sends the **whole** program on every write, and sends the name too. The "save" clicks on Monday and Tuesday sent nothing on the network: everything left at once when the program was renamed.

Example read (program 10, Monday then Tuesday):
`00 22 | 33 2a | 40 22 | bd 0a …` → 0:00 17 °C, 6:30 **21 °C**, 8:00 17 °C
`00 24 | 39 30 | 48 22 | bd 0a …` → 0:00 18 °C, 7:10 **24 °C**, 9:00 17 °C
Entered in the app: 6:30 and 7:10, bytes `33` and `39` (= 8×6+3 and 8×7+1).

## Output state of a room ✅
`v[10]` bit 0 = output active. Seen on 17 Nov. at 11:15: setpoint of Miam forced to 23 °C for 21.9 °C measured, `v[10]` goes from `00` to `01` in under 2 min. Everything else in the record is unchanged (temperature excepted).

**The cache can be hours out of date** (18 Dec.): in mode `00` the unit returns what the thermostat last reported, and a thermostat only reports now and then. During a night and a morning of heating (setpoint 22 °C, 19.7 °C measured, radiator warm) the output bit stayed at 0 for every room and the temperature changed only twice in 10 hours. A radio refresh (mode `04`) of the same room then returned 21.4 °C and output active, and the cache followed. The integration therefore does a radio read of each reachable thermostat every 10 min.

## `PK 1` (the "boiler" output of the PH-BP1-P9)
While Miam was heating (`v[10] = 01`), the record of `PK 1` did not change and `803f 0001 00` ("element that switched the boiler on"?) answered `0000`. Hypothesis 🟡: rooms are **non-priority** elements (`v[4]` bit 3, `09`/`29`), which do not drive the boiler, hence no change. To be confirmed with a priority element.
Element `54 09 01`, name `PK 1`, invisible in the app (it is not a room). Record `19 26 00 00 00 00 80 00 20 00 2a 00 00` + `01 00 00 ff`. **On/off state** 🟡 (erotel): offset 10, bit 0. It went from `02` to `03` when a priority valve head opened and requested heat, and back to `02` when the heads stopped requesting it. This fits the hypothesis above (non-priority elements do not drive the boiler).

## Setpoint and mode (capture 3, WC, checked by read-backs)
Read, in the `8050` record: `v[5]` = **setpoint in half-degrees** (0x26 = 19.0 °C) ✅, `v[4]` = flags: `09` = auto, `0a` = manual ✅ (bit 0 = auto, according to the spec).

Write: tag `0050` (no bit 15), length `1e` (30 bytes), 🟡:
`63 15 | adr | 01 | program | mode | setpoint | 00 00 | on/off | 00 00 | name(16) | <room> 26` (corrected by capture 9; the order of `01`/`program` had been swapped)
`mode` values seen: `00` = manual, `02` = auto (with temporary setpoint).
`on/off` (byte 9 of the value) ✅: `00` = on, `02` = off. Off: `v[4]` goes from `09` to `0d` (bit 2) and the setpoint read is 0.0.
Changing program ✅: `program` field + `setpoint` = that of the new program (the app sends both; the unit reads program and setpoint back).
"Dependent" option: greyed out in the app for this thermostat type, like the keypad lock.
**Write tested ✅ (17 Nov., Miam, identical values)**: the unit answers with the full room record (`8050 4025 …`), and a read 3 s later is identical. The last 2 bytes are `v[33]` (room number) and `v[14]` of the record read. The read-back confirms every write. The app then "refreshes" with `8050 0004 6315 <adr> 04`, then queries the counter `7fff 0004 0037 0000` (constant reply `00000000`).

The unit **accepts a setpoint in auto mode**: it stays at `09` with the new setpoint (19 → 21 °C read). So the lock does not exist on the unit side: it is in the thermostat, or nowhere. Keypad lock: no effect on this thermostat type (the app unticks the box after "actualize"), no dedicated frame.
"Eye" icon + date in the app: last exchange with the device. Hypothesis ❓: the last 3 bytes of the record `8a xx yy`.

## Summer mode and holiday (capture 5)
| Function | Read | Write |
|---|---|---|
| **Summer mode** (`LR` = "Letní Režim") | `cc52 0000` → `cc52 4001 <A/N>` ✅ | `4c52 0001 41` (`A` = on) · `4c52 0001 4e` (`N` = off) ✅ |
| **Holiday** | `803a 0000` → `803a 4004 <4 bytes>` ✅ | `003a 0002 0803` (on) · `003a 0002 0403` (off) 🟡 |

Every write is confirmed by a reply that returns the new state. Holiday state: off = `20 23 08 00`, on = `00 33 08 00` (bit 5 of byte 0 cleared, bit 4 of byte 1 set). **Holiday period** (capture 6): tag `000e`, 11 bytes, in a grouped `7fff` frame followed by `003a 0002 XX03` ✅:
`start(yy mm dd hh mn) | end(yy mm dd hh mn) | temperature`
- year = year − 2000, **month from 1 to 12**, temperature in half-degrees (`0e` = 7.0 °C, `1e` = 15.0 °C).
- Verified example: 19/11/2026 10:00 → 19/12/2026 12:00 at 7 °C = `1a 0b 13 0a 00 | 1a 0c 13 0c 00 | 0e`.
- Reply: `800e 400b <same 11 bytes>` + the `803a` state.
- Activation = bit `0x10` of byte 1 of the `803a` state (`00 33 08 00` on, `00 23 08 00` off) ✅. Byte 0 is `20` or `00` depending on the last write: meaning ❓.
- Toggle replayed as the app does it: on = `0803`, off = `0403` (`0003` and `0c03` also exist, ❓).
- 7 °C = "frost protection".

**Central setback = "absence" mode** (manual, no dates, unlike holiday; capture 7): same tag `003a`, ✅ for the writes seen, 🟡 for their meaning:
- enable: `003a 0002 0503` → state `21 23 08 00` · disable: `003a 0002 0003` → state `00 23 08 00`.
- Bit 0 of byte 0 of the state = setback active.
- **Setback temperature** (capture 8): tag `5456`, 1 byte in half-degrees ✅. Write `5456 0001 14` (= 10.0 °C) → reply `d456 4001 14`. Read `d456 0000` → `d456 4001 <byte>` ✅. Default 26 °C (`34`).
- **Real effect** ✅: once active, the setpoint of **all** rooms (`v[5]` of the record) equals the setback temperature (10 °C read during the test), instead of the program. ~~`v[13]` = setback flag~~: **wrong**, `v[13]` bit 7 stays at 1 on every room after deactivation (checked by the client on 17 Nov.); meaning of `v[13]` ❓. To know whether absence is active, read the `803a` state (bit 0 of byte 0). It is therefore a global fallback, not a fixed 3 °C drop.

Hypothesis on the write mask `003a 0002 MM 03` (byte `MM`) 🟡: bit 0 (`01`) = setback, bit 2 (`04`) = holiday "off", bit 3 (`08`) = holiday "on". The values seen fit (`04`, `08`, `0c`, `05`, `00`). The app therefore sends the whole mask every time: **the integration must read the state and keep the other bits** before writing, otherwise it may cut the setback when toggling holiday. To check before any write. Central setback: not captured yet.

## Writes
Only replaying writes seen in the app is acceptable, never an invented frame.
