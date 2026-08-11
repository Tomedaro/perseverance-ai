# Tasker 6.7.6-beta calibration project

This directory contains the first safely generated Tasker artifact for the
Tasker/Syncthing task-initiation transport.

The calibration project is deliberately non-authoritative. It contains:

- one Tasker project;
- one native Scene V2 dialog;
- one task that opens that dialog;
- no profiles;
- no file, notification, shell, network, plugin, accessibility, or transport
  actions.

Its purpose is to establish a real Tasker 6.7.6-beta import/export fixture
before generating the operational project. Tasker's XML representation is not
a documented stable API, and Scenes V2 remains a beta surface.

## Generate and verify

```bash
python3 modules/programs/ai/task-initiation-bridge/tasker/generate_tasker_calibration.py
python3 modules/programs/ai/tests/task_initiation_tasker_project_smoke.py
```

Generated files:

```text
generated/PerseveranceTaskInitiation-SceneCalibration-6.7.6.prj.xml
generated/PerseveranceTaskInitiation-SceneCalibration-6.7.6.tasker-uri.txt
```

## Phone procedure

1. Disable Tasker temporarily.
2. Import the `.prj.xml` file as a project.
3. Inspect the project. It must contain only `PAI TI Scene Calibration` and the
   `PAI TI Calibration` scene.
4. Re-enable Tasker.
5. Run `PAI TI Scene Calibration` manually.
6. Confirm the dialog renders and each of the four buttons dismisses it.
7. Export the imported project back to XML without editing it.
8. Upload the exported `.prj.xml` for semantic round-trip comparison.

Do not merge this calibration artifact into the operational Tasker project.
The round-tripped export becomes an immutable fixture used by the production
project generator.
