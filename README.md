# Tilt Monitor

A small monitoring system for the tilt of a structure or a slope. A sensor measures, encrypts the data and sends it by radio. A computer verifies each message, stores it, reviews it and writes the report automatically.

[![The sensor is tilted until it exceeds the limit and the alert appears. Then a changed message and a repeated one are rejected, and the blocked radio leaves an empty space in the data](images/demo.gif)](https://alexismuela95.github.io/tilt-monitor/demo/)

**[Open the demo](https://alexismuela95.github.io/tilt-monitor/demo/)** on a computer or a phone. Drag the sensor, move the limit and try to deceive the system. On a phone, the drawing can follow the sensor of the phone.

It is a prototype made with two low-cost boards, to study the complete process of a monitoring system. It is not certified equipment and should not be used to decide the safety of a structure.

## What it does

![The path of the data: the node measures and encrypts, the radio carries 20 bytes, the base passes the message without having the key, and the station verifies, stores, reviews and reports](images/path.png)

| Stage | Method |
|---|---|
| **Measure** | 100 samples of an accelerometer are averaged. A reading taken with the sensor in movement is marked as doubtful |
| **Protect** | The message is encrypted with AES, and a seal detects any change |
| **Send** | LoRa radio, without internet or a telephone network |
| **Verify** | A message that was changed, repeated or sent by another device is rejected, and the reason is stored |
| **Store** | SQLite database. The original message is kept |
| **Review** | Lost messages, silence, low battery and changes over the limit are detected automatically |
| **Report** | A page with the figure and the conclusion is written every hour |

## Test with the two boards

![The node of the test: its screen shows the level, the two tilts, the total and the limit](images/board.jpg)

![Eighteen minutes of real data: the sensor was still, then it was tilted and exceeded the limit, and then a cable came loose and the board reported the failure](images/desk-test.png)

One board measured and the other received, on the same desk. The 111 messages arrived encrypted and were verified. The node was restarted once during the test, and the station recognized it.

The cable came loose by accident when the sensor was moved. The board continued to send messages, but marked them as a sensor failure. Without that mark, the zeros could have been taken as a sensor that was level and still.

The data is in [`docs/desk-test.csv`](docs/desk-test.csv). The accuracy and the range of the radio have not been measured yet: the [procedure](docs/field-tests.md) is ready.

## The automatic report

![Example of the report with simulated data: node 1 has been over 1 degree since the sixth day](images/report-example.png)

*Simulated data, to show the report. The sensor starts to move on the fifth day.*

Three rules avoid false conclusions:

- **One high reading is not an alert.** Three in a row are necessary, and three low ones to end it.
- **Doubtful readings are not used,** but they are stored and counted.
- **A hole in the data is drawn as a hole.** The line does not join readings with missing messages between them.

## Why the data is encrypted

A radio message can be received by anyone nearby. Without protection, another person could read the measurement, change it, or repeat an old one so that everything seems normal.

![The first message had 31 bytes of text and 312 milliseconds in the air. The encrypted one has 20 bytes and 226 milliseconds](images/message.png)

The base only passes the message to the computer and does not have the key. If somebody takes the base, the data is still protected.

The seven bytes of the measurement are written by a function verified with [Cascabel](https://github.com/alexismuela95/letters-in-the-air/tree/main/cascabel), the language that I made for this board. It checks that every angle fits in the message and that no value is lost.

## Try it without the boards

```bash
pip install -r requirements.txt
python -m station simulate    # seven days of simulated data. Open report/index.html
python -m pytest
```

## With the boards

| Part | Detail |
|---|---|
| Boards | Two Heltec WiFi LoRa 32 V3, with their antennas |
| Sensor | GY-521: SDA to GPIO 2, SCL to GPIO 4, VCC to 3V3, GND to GND |
| Library | [heltec_esp32_lora_v3](https://github.com/ropg/heltec_esp32_lora_v3) |

Connect the antennas before supplying power. The radio uses 915 MHz: check the frequency allowed in your country.

```bash
python -m station key                     # creates the key. Git ignores it
# load firmware/node on one board and firmware/base on the other
python -m station listen --port COM3 --view
```

The option `--view` shows the same page of the demo with the live data of the board, at `http://localhost:8000/?live`.

## Limitations

- **The key is stored in the node.** A person who takes the node and has the right tools could read it. Each node should have its own key.
- **The radio can be blocked.** The system cannot avoid it, but it warns when the messages stop.
- **The sensor should be installed close to horizontal.** The calculation loses precision when it is almost vertical, as it was in part of the test.
- **Temperature changes the reading** of this sensor, and it is not corrected yet.
- **It measures the tilt of one point.** It does not measure settlement, or the movement at depth that a borehole inclinometer measures.

Author: [Alexis Muela](https://github.com/alexismuela95). Code under the [MIT License](LICENSE).
