# Beam image panel

Compares the image of a screen camera with the Gaussian spot that its centroid and sigmas describe. It answers one
question: **can I trust the centroid and sigma of this screen?**

![The panel on SCN06](doc/panel.png)

In this picture the camera's numbers are wrong (match 10 %): the virtual image is a wide, faint band, while the real spot
is small. The fit finds the right place, but the spot is not a Gaussian (match 64 %).

**For display, not for protection or feedback.** The numbers come from the `beamimage` IOC, which only reads the cameras.
How it calculates them: <https://github.com/infn-epics/beam-image>.

## Open it

In `diagnostics_demo.bob`, button **Beam image** in the **Camera** tab or in the **Orbit** tab. Choose the screen from
the menu at the top right.

### From another display

Open `beam-image.bob` with the macro `SCREEN` set to the screen to show first; leave it out (or empty, or `AUTO`) for
AUTO, the screen the beam is on. Nothing else is needed. For example, a button next to SCN06 in a synoptic, with the
path from that display's folder:

```xml
<widget type="action_button" version="3.0.0">
  <name>Beam image SCN06</name>
  <actions>
    <action type="open_display">
      <file>diag/beam-image/beam-image.bob</file>
      <macros><SCREEN>SCN06</SCREEN></macros>
      <target>window</target>
      <description>Beam image SCN06</description>
    </action>
  </actions>
  <text>SCN06</text>
</widget>
```

| Macro | Default | Meaning |
|---|---|---|
| `SCREEN` | AUTO | screen shown when the window opens: its name (`SCN06`, case does not matter) or the menu label (`SCN06 SIM`). An unknown name gives AUTO, and the title says `no screen <name>`. The menu can still change it; each window keeps its own |
| `CONFFILE` | `../../../deploy/values.yaml` | the configuration, relative to this folder |
| `SIM` | `false` | `true`: the simulated screens in the menu too |
| `BEAMP` | `LEL:BEAM` | the beam image IOC whose `ACTIVE:NAME` AUTO follows |

The panel does not insert screens, start cameras or change gain and exposure: use their own panels. It does set the
magnets acting on the screen, and can start automatic scans of them.

The window is 1690 pixels wide: on a smaller screen, zoom out (the menu at the top right of Phoebus).

## Read it

1. **Status**, top left. Green: there is light and it is not saturated. Yellow: saturated, camera stopped or screen out.
   Red: no connection or wrong image size. Grey: no light. The text next to it says what is wrong.
2. **Last new image**. If it keeps growing, the image is old, and so are all the numbers.
3. **Match**, for the camera's numbers and for the fit: how much light the real and the virtual image share. Green from
   70 %, yellow from 40 %, red below.

| Camera | Fit | Meaning |
|---|---|---|
| high | high | the camera's centroid and sigmas are right |
| low | high | the camera's numbers are wrong, usually because of the screen's bright ring or a reflection. Use the fit |
| low | low | the spot is not a Gaussian, or there is more than one. Look at the image, not at the sigmas |

| On the panel | What it is |
|---|---|
| Real image | the camera, only inside the screen and without background. The brightest point always has full colour: compare intensities with *Peak above background* |
| Virtual image | the Gaussian made from the numbers chosen in *Virtual image from* |
| Difference | red where the real image is brighter, blue where the virtual one is |
| Profile X, Y | projections of the two images |
| Centroid, Sigma, Tilt | from the camera's statistics and from the fit. Sigmas are along x and y of the image |
| Peak above background | the brightest point. It also changes when the beam is only focused differently |
| Total light | sum of the light inside the screen, without background: the one to use as beam intensity. In camera counts, not pC: compare it only at the same gain and exposure, and not when saturated. The laser and reflections count too. For the charge use the FCTs |
| Saturated pixels | above 0.01 % the status becomes `SATURATED`: lower gain or exposure |

## Controls

They act on the IOC, so they change what **every** console sees.

- **Virtual image from**: `CAMERA` or `FIT`. It changes the pictures and profiles; both columns of numbers stay.
- **Use this image as dark**: takes the image shown as background. Do it with the beam off and the screen inserted.
- **Subtract it**: uses the dark image or not. The dark image is lost when the IOC restarts.
- **Save image** (in the *Real image* box): the camera writes the next images (how many: the number beside it) as
  TIFF, full size and raw, in `snapshots/<yyyymmdd>/` inside the scans' camera image folder (by default
  `/nfs/data/scans`), named `<name>_<hhmmss>_001.tiff`, `<name>` from the field beside it (the screen's name until
  changed, for every console); `index.csv` there gets a row with the time, the fit, the
  charge and every magnet's readback. The text at the bottom of the image says when it saved, or why not (red). It works without beam
  too, but not while a scan is saving images.

## Charge and magnets (right column)

**Charge on this screen**: the last shot, and the charge summed while the screen was inserted, from the `charge_pv` set
in `values.yaml` for this screen. *Reset the total* sets it back to 0 for every console, after a confirmation.

**Magnets acting on this screen**: one row per magnet listed in `elements` for this screen in `values.yaml`, in that
order. The rows are built by the panel from what the IOC publishes (`ELEM:JSON`): to add a magnet, add it in
`values.yaml` and restart the IOC; the panel needs no change.

| In a row | What it is |
|---|---|
| name | hover for the type and the PV of the power supply |
| state | green: on; grey: off; red: anything else (standby, interlock, error) |
| readback | yellow when far from the setpoint |
| setpoint | write it, or step it with the arrows (or arrow keys) by the row's *Step*. Limited to the magnet's `min` and `max` from `values.yaml` if set, otherwise to the power supply's own |
| Step | how much the arrows change the setpoint. It starts from the magnet's `step` in `values.yaml` (if missing: 0.05 for correctors, 0.2 quadrupoles, 0.5 solenoids, 0.1 dipoles); change it here, for this console only: it holds for that magnet on every screen until Phoebus is closed |
| Scan | chooses this screen and magnet in the scan window, and opens it |

The red line above the rows lists the magnets with a problem: not on, not answering, setpoint outside its `min`/`max`,
or readback far from the setpoint. At most 15 rows fit; the panel says so if there are more.

Switching a power supply on or off is not done here: use its own panel.

## Automatic scans

*Scans...* (or *Scan* in a magnet row) opens the scan window. Choose the *Screen*, then the *Magnet* from the menu of
that screen's magnets. The scan steps the magnet from *From* to *To* and measures the beam on the screen at each step;
the plots fill in as it goes.

- It moves a magnet, for every console: *Start* asks for a confirmation.
- *Stop* stops it and puts the magnet back where it was. A failed scan (beam lost, screen pulled out, magnet off or not
  arriving) puts it back too. At the end it goes back if *Setpoint back at the end* is `YES`.
- It runs only if `scan_enable: true` is set for the beam image IOC in `values.yaml`.
- *Save camera images* = YES: the camera writes every image of each step as TIFF, full size, in a new folder of the
  scan inside *Folder* (a path as the camera IOCs see it, by default `/nfs/data/scans`), with `index.csv` giving
  each step's setpoint and fit. *Images saved in* shows where the last scan put them, and how many.
- *Write the scan to a file* = YES (the default at ELI): every scan, finished, stopped or failed, is written as a CSV
  file in *Folder* (as the beam image IOC sees it: at ELI `/nfs/data/beamimage/scans`), named
  `<yyyymmdd-hhmmss>_<screen>_<magnet>.csv`. `#` lines at the top give the settings, the outcome, every magnet of the
  screen at the start and the results; then one row per step with setpoint, readback, x, y, the sigmas and the fitted
  sigmas. *File* shows the last one; *Write to file* writes the last scan again, also if it was not saved.
- **Any fault or error blocks it**: the red text under *Start* lists every reason (the screen without a usable spot,
  not inserted, charge not answering, any magnet of the screen off, in interlock, not answering, outside its limits, or
  with readback away from setpoint), and *Start* stays greyed out until it is empty. A fault during a scan stops it at
  once and puts the magnet back.

Results: for a corrector, *Centroid X / Y per unit*, how far the spot moves per ampere. For a quadrupole or solenoid,
*Waist at*, the setpoint that makes the spot smallest, and that smallest sigma. Empty (NaN) means the scan did not
cross the waist, or the magnet does not change that sigma.

## Spectrometer

On a screen with a `spectrometer` in `values.yaml` (at ELI: SCN06, after DIP01) the magnets box has a
**Spectrometer...** button. Its window shows the beam's kinetic energy from the centroid and at the profile's peak,
the rms energy spread (relative and in MeV), the deviation from the centre, the energy of the centre from the dipole
readback, and the dipole current that would centre the spot. **Centre** (with confirmation) moves only the dipole,
in steps of at most *Largest dipole step*, until the spot is within *Centred within* of the centre; *Stop* or any
fault puts the dipole back. The dipole calibration, the centre and the dispersion are written out in `values.yaml`.

With `sigma0: 0` the spread includes the betatron size of the beam: it is an upper limit.

## Simulation

An orange **SIMULATION** label (in the magnets column and in the scan window) means the beam image IOC runs with
`simulate: true`: cameras, screens, charge and magnets are simulated inside it, and nothing real is read or moved. The
magnet rows then drive the simulated power supplies (`<prefix>:SIM:<magnet>`). Faults to try the panel with are set
by PV, e.g. `<prefix>:SIM:QUAD01:FAULT` = `INTERLOCK`: see the IOC's README.

The Screen menu lists only the real screens. To list the simulated ones too ("SCN01 SIM"...), open the panel with the
macro `SIM=true`.

## Screens

The menu is read from `deploy/values.yaml` when the panel opens: every device of every IOC with `devtype: beamimage`.
To add a screen or change an aperture:

1. edit `beamimage` in `deploy/values.yaml`, commit and push;
2. sync `eli-beamimage-ioc` in ArgoCD;
3. restart the pod `beamimage-0`: the IOC reads its configuration only at start;
4. `git pull` on the consoles and open the panel again. The panel itself needs no change.

State on 16 December 2026:

- Sizes are in **pixels**. For mm the IOC needs `um_per_px`, the size of a pixel on the screen. The marks engraved on the
  screen holder are 92.2 px apart on SCN05 and 45.4 px on SCN07; their distance in mm is still to be found.
- SCN03 and SCN04 use a **provisional**, smaller aperture: no image shows their ring. A beam near the edge can be cut.
- The aperture of SCN02 comes from an image of 24 June 2026.
- SCN07 has a camera binned 2 x 2 with 12 bits: its pixels are twice as large as the others'.

## If it does not work

| What you see | Cause |
|---|---|
| *Configuration not found* | the console has no `deploy/values.yaml` next to `opi/`, or the macro `CONFFILE` is wrong |
| *No beam image IOC* | `beamimage` is missing or disabled in the local `values.yaml`: `git pull` |
| a screen is missing from the menu | the local copy of the repository is old: `git pull`, open the panel again |
| a screen is in the menu but disconnected | the IOC was not restarted after the change |
| all screens disconnected | the pod `beamimage-0` is not running, or the gateway does not know it. The gateway reads its address list only at start, and restarting it interrupts all consoles for about half a minute |
| `DISCONNECTED` on one screen | its camera IOC does not answer |

## Files

| File | Content |
|---|---|
| `beam-image.bob` | the window: title, menu, and the panel embedded in it. Open this one |
| `beam-image-panel.bob` | the panel of one screen. Macros `P` (IOC prefix), `S` (screen), `U` (unit), set by the script |
| `magnet-row.bob` | one magnet. Macros set by `Scripts/magnet_rows.py` |
| `spectrometer.bob` | beam energy and spread on a spectrometer screen, centring with the dipole |
| `scan.bob` | the automatic scan window. Macro `P` |
| `Scripts/select_screen.py` | reads `values.yaml`, fills the menu and loads the panel |
| `Scripts/magnet_rows.py` | builds the magnet rows from `ELEM:JSON` of the screen shown |
| `Scripts/scan_magnets.py` | fills the scan window's *Magnet* menu from `SCAN:ELEMENTS` |

Macros of `beam-image.bob`: see [From another display](#from-another-display).
