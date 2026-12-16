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

The panel does not insert screens, start cameras or change gain and exposure: use their own panels.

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
| `Scripts/select_screen.py` | reads `values.yaml`, fills the menu and loads the panel |

Macros of `beam-image.bob`: `CONFFILE`, the path of `values.yaml` relative to this folder (`../../../deploy/values.yaml`),
and `SCREEN`, the screen shown first (optional, otherwise the first of the list).
