"""
About page — project overview and system info.
"""
from __future__ import annotations

import gradio as gr

from hardware.button import ButtonService
from hardware.led import LedService
from hardware.rfid import RfidService


def build_about_tab(button: ButtonService, led: LedService, rfid: RfidService) -> None:
    stub_badges = []
    if button._stub_mode:
        stub_badges.append("🔶 Button: **STUB MODE** (no RPi GPIO detected)")
    else:
        stub_badges.append("✅ Button: **LIVE** (RPi GPIO)")
    if led._stub_mode:
        stub_badges.append("🔶 LED: **STUB MODE**")
    else:
        stub_badges.append("✅ LED: **LIVE** (RPi GPIO)")
    if rfid.is_stub():
        stub_badges.append("🔶 RFID: **STUB MODE** (no MFRC522 detected)")
    else:
        stub_badges.append("✅ RFID: **LIVE** (MFRC522)")

    hw_status = "\n".join(stub_badges)

    gr.Markdown("""
# RefTrack — Referee Gesture Classification System
Michal Heles · 2025-26 Project One
                
---

## Basic Information
                
**RefTrack**, is a referee tracking assistant for any scorer desk* at basketball games. Developed by **Michal Heles**, first-year student at Howest University of Applied Science. 
This assistant watches referees in real time, during a basketball game, and tracks the signals they call into a user-friendly dashboard. Users can easily and quickly read information from this dashboard and adapt accordingly the game metrics (score, time, jump ball arrow*, etc.). 

Dashboard is displayed on a touchscreen but physical manipulation or correction of the dashboard is, in normal circumstances, not needed. The project is designed so that the users don’t have to manipulate with the device, it’s designed to provide **support** and confirmation of the game situations to **keep up the stability and flow** of the game undisturbed. It’s **NOT** suppose to replace human behind the desk. It’s suppose to be his tool.

The model is still a **prototype** and can only recognize 6 distinct referee signals (Substitution, Jump ball, Foul, Shot-clock violation, ball left, ball right) with a camera of average quality. The project can be even more developed in the future by adding more classes and cameras on the basketball court. 

Although, the project is just a prototype, it already captures the **most significant**, influential calls of the game. So the project is **perfect for small clubs** with low budget and few people behind the scorer desk. This device can be useful to them and even in few people, make the flow of the game stable.

---
*Scorer desk is a table in the middle of the basketball court where a few people sit. These people control the game board - time, score, substitutions, time-outs, etc.

*Jump ball arrow is a scorer desk tool which shows which team will have the possession of the ball after the next jumpball occures.
                

                
## Functionality

The project starts with a good dataset. Collected data of referee calls makes up a strong dataset which is used for YOLO v26 model training. This model is saved on the Raspberry Pi, where the whole application runs, with all packages needed installed. USB camera is connected to Raspberry Pi and sending real-time footage for the Raspberry Pi to process.  This is where the YOLO model comes in play again, it uses object detection technique to recognize the correct referee signal and sends and immediate response to the dashboard. Its automatically saved in the database which is then displayed. The database runs in the backend and is connected internally to FastAPI. 


                
## Implementation

RefTrack is just a prototype but that does not mean it cannot be useful. This project is perfect for small clubs or lower league games. I have been part of scorer desk community and the players community for 7 years now so I have seen the problem from both sides and from that experience I can tell that small clubs usually have less people willing to come help to the games. Smaller clubs have lower budget, so they cannot afford paying people for helping at those match ups. That’s where RefTrack can help. Scorer desk is a job for 3-4 people in amateur competitions up till 14 in the Pro leagues. RefTrack can either reduce the number of people needed behind the scorer desk or it can help new people learn how does it work.

                

## Gesture Classes

Ball Left · Ball Right · Substitution · Jump Ball · Foul · Shot-Clock Violation

## Hardware Components

- **Raspberry Pi 5** — primary compute + GPIO host  
- **USB** — live video input  
- **Push Button** — GPIO trigger for manual turn on / off device  
- **LED** — visual feedback (on / new record)
- **MFRC522 RFID Reader** — SPI-connected scorer desk identification

---

## Hardware Status
""")
    gr.Markdown(hw_status)
    gr.Markdown("""
                
---

## Project Info

| | |
|---|---|
| **Repository** | 2025-26-projectone-ctai-HelesMichal |
| **Author** | Michal Heles |
| **Year** | 2025-26 |
| **Model** | YOLO26n (yolo26n.pt) |
| **Framework** | Ultralytics · Gradio · FastAPI |

---
                                               
## Images
...
                    
""")