# Project Definition (PD) — P1 CTAI

Fill in every table below, just like you did with the real PD.

---

## 1. Project identity

| Field                | Your answer                                      |
| -------------------- | ------------------------------------------------ |
| **Working title**    | RefTrack – version 3                             |
| **Student name**     | Michal Heles                                     |
| **Sparring partner** | Dominik Proksa                                   |
| **Project type**     | [x] Vision [ ] Keypoint detection [ ] Non-visual |

---

## 2. Concept & impact

| Topic            | Your answer                                                   |
| ---------------- | ------------------------------------------------------------- |
| **Objective**    | Develop a working AI prototype for improved referee           |
|                  | tracking during basketball games                              |
| **Target group** | People behind the scorer desk during a basketball game        |
| **Core problem** | Helps the target group keep track of referee calls to         |
|                  | keep the pace of controlling the game stable and create       |
|                  | a stress-free environment during high-paced games that        |
|                  | require full focus. RefTrack takes part of the responsibility |
|                  | on itself, making it easier for the people.                   |
| **Key question** | How can a scorer table navigate through the game more         |
|                  | easily while reducing mistakes in writing a match record?     |
| **Impact**       | The target group can ease up because RefTrack is always       |
|                  | watching the referee while providing a human-readable report  |
|                  | to the scorer desk. The scorer desk then makes fewer mistakes |
|                  | and is less stressed during the game.                         |

---

## 3. AI & data pipeline

### 3A. Method & data

> **Note:** Standard **image classification only** (single label per image, no boxes/keypoints) is **not allowed**.

| Requirement                    | Your answer                                                        |
| ------------------------------ | ------------------------------------------------------------------ |
| **Dataset — how & where**      | Self-recorded videos of referee signals performed by the students, |
|                                | friends, and various people in different environments and lighting |
|                                | conditions. Data augmentation via brightness/lighting level        |
|                                | adjustments to increase sample count and improve model robustness. |
|                                | Online videos may be used to supplement the dataset if needed.     |
| **Classes (min. 4, target 6)** | 1. Ball Left 2. Ball Right 3. Foul 4. 24-second violation          |
|                                | 5. Jumpball 6. Substitution                                        |
| **Volume**                     | [x] ≥ 100 annotations **per class** planned — yes,                 |
|                                | rough count: 100+ per class                                        |

| Class name            | Planned # samples / annotations |
| --------------------- | ------------------------------- |
| Ball Left             | ≥ 100                           |
| Ball Right            | ≥ 100                           |
| Foul                  | ≥ 100                           |
| 24-second violation   | ≥ 100                           |
| Jumpball              | ≥ 100                           |
| Substitution          | ≥ 100                           |


### 3B. Training & export

| Project type           | Your choice & model                                                          |
| ---------------------- | ---------------------------------------------------------------------------- |
| **Vision**             | Recent **YOLO** model trained in Python — model name/version: YOLO v26       |
| **Keypoint detection** | --                                                                           |
| **Non-visual**         | Data Augmentation                                                            |

| Topic                    | Your answer                                                                                      |
| ------------------------ | ------------------------------------------------------------------------------------------------ |
| **Model information**    | YOLO v26 — trained on custom referee signal dataset, exported as `.pt`, stored in `RPi/ai/`      |
| **Training environment** | [x] Laptop [ ] RPi [ ] Cloud                                                                     |
| **Export to RPi**        | Trained model file transferred to `RPi/ai/` directory on the Raspberry Pi                        |

---

## 4. Hardware & Makerlab plan

### 4A. Mandatory hardware

| Requirement                       | Your implementation                                                      |
| --------------------------------- | ------------------------------------------------------------------------ |
| **Headless-first**                | [ ] Physical button start/stop [ ] Gradio only [x] Both — describe:      |
|                                   | one physical button on the enclosure starts/stops the system;            |
|                                   | full control is then handled through the Gradio interface                |
| **Visual feedback (mandatory)**   | 7-inch LCD touchscreen. Tab 1: match report with jumpball arrow,         |
|                                   | side arrows, and quarter indicator bar.                                  |
|                                   | Tab 2: overview of referee calls counted per quarter.                    |
| **Hardware feedback (mandatory)** | LED on the front of the enclosure blinks for 2–3 seconds on system       |
|                                   | boot, blinks once per new record added. Connected to Raspberry Pi        |
|                                   | via GPIO/I2C. Protected by a plastic cover.                              |
| **Extra sensor or actuator**      | RFID module (only users with an authorised badge can access the system). |
|                                   | Hidden behind the front panel with an engraved marking indicating the    |
|                                   | scan spot. Connected to Raspberry Pi via GPIO/I2C. Camera connected via  |
|                                   | USB, streams live video to the AI model running on the Pi.               |


### 4B. Build quality (Makerlab)

| Criterion            | Your plan                                                                                       |
| -------------------- | ----------------------------------------------------------------------------------------------- |
| **Housing**          | Laser-cut plywood box with finger joints (glued), sliding lid. 7-inch touchscreen mounted       |
|                      | on two hinges on top (foldable) when not in use. Ventilation opening on the side to prevent     |
|                      | overheating.                                                                                    |
| **Cable management** | All wiring runs inside the enclosure. Only power supply cable, USB (camera), and HDMI exit      | 
|                      | the box.                                                                                        |
| **Safety**           | No exposed electronics; all components fixed in position inside the enclosure.                  |
| **Aesthetics**       | Clean wooden look, engraved markings on the front, all internal components secured and not      |
|                      | visible from outside.                                                                           |

---

## 5. Software & visualisation

### 5A. Gradio interface (mandatory pages)

| Page                   | Content you will show                                                                |
| ---------------------- | ------------------------------------------------------------------------------------ |
| **About & onboarding** | Project description, target group, implications, developer info, and a tutorial      |
|                        | explaining setup, functionality, and usage for new users.                            |
| **Data**               | Real-time referee call history + 4 quarter selector fields at the top, scrollable    |
|                        | timestamped log (e.g. "Substitution – 16:52:24"), per-record edit/delete/add/reorder |
|                        | functionality, jumpball arrow, side arrows.                                          |
| **Operating**          | One start/stop button to activate the system. LED blinks on start (2–3s) and once    |
|                        | per new record. Simulation tab for manually controlling the interface without live   |
|                        | camera tracking.                                                                     |
| **Debugging**          | Manual text input to test interface functions and hardware I/O without affecting the |
|                        | live database or system state. Used to debug the interface independently from        |
|                        | the camera/AI pipeline.                                                              |

| **Link to kickoff codebase** | [[https://github.com/howest-mct/2025-2026-ProjectOne-CTAI-HelesMichal]](https://github.com/howest-mct/2025-2026-ProjectOne-CTAI-HelesMichal) |
| ---------------------------- | -------------------------------------------------------------------- |
| **Extra pages (optional)**   | 


### 5B. Backend & data

| Component    | Your answer                                                                |
| ------------ | -------------------------------------------------------------------------- |
| **Database** | Deployed via Docker (compose.yaml), managed through Adminer. 6 tables:     |
|              | Games, Records, ActionType, Teams, Locations, AuthenticationUsers.         |
|              | RFID scan → game setup (Teams + Location + timestamp) → new Games          |
|              | record → each AI detection appends a record to Records linked by id_game.  |
| **Docker**   | [x] Yes — compose.yaml in ./RPi/api  [ ] No — justification:               |
| **API**      | Gradio (frontend) + FastAPI (backend). FastAPI handles all database CRUD,  |
|              | receives AI inference results, and communicates with hardware (LED, RFID,  |
|              | button).                                                                   |

---

## 6. System architecture (block diagram)

Paste your diagram below (image or Mermaid). Use these **colours**:

| Colour | Meaning                                  |
| ------ | ---------------------------------------- |
| Red    | Microcontroller (Raspberry Pi) or laptop |
| Green  | Sensors                                  |
| Yellow | Actuators                                |
| Grey   | Display                                  |
| Blue   | Power supply                             |

**Also label:** where AI runs (Pi vs laptop) and what each model does.
|  Explanation  | AI runs on the **Raspberry Pi**. The YOLO v26 model processes the live USB camera footage     |
|               | and classifies referee signals in real time. Results are sent to FastAPI, which updates the   |
|               | database and triggers hardware feedback (LED) and the Gradio interface.                       |

```mermaid
flowchart TD
    PWR["🔵 Power supply (USB-C)"]:::blue --> RPI

    subgraph RPI["🔴 Raspberry Pi"]
        AI["YOLO v26\nReferee signal classification"]
        API["FastAPI backend"]
        GRAD["Gradio interface"]
        DB["Docker DB\n(Games / Records / Teams…)"]
        AI --> API
        API --> GRAD
        API --> DB
    end

    CAM["🟢 USB Camera"]:::green --> AI
    RFID["🟢 RFID module (I2C)"]:::green --> API
    BTN["🟢 Physical button (GPIO)"]:::green --> API

    API --> LED["🟡 LED indicator (GPIO)"]:::yellow
    GRAD --> LCD["⬜ 7-inch LCD touchscreen"]:::grey

    classDef blue fill:#bfdbfe,color:#1e3a8a
    classDef green fill:#bbf7d0,color:#14532d
    classDef yellow fill:#fef08a,color:#713f12
    classDef grey fill:#e5e7eb,color:#1f2937
    