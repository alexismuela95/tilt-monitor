# Procedure of the field tests

Written before the measurements. All the results are published, also if they are not good.

## 1. Accuracy

**Question:** how different is the measured angle from the real one?

1. Fix the sensor to a rigid board. Mark two supports separated by a known distance *L*, for example 500 mm.
2. Leave it flat for 2 minutes. This is the zero.
3. Raise one end by a known height *h*. The real angle is `arcsin(h / L)`.
4. Wait for 12 messages in each position: 5, 10, 20, 40 and 80 mm, and then return to zero.
5. Repeat the complete series once.

```bash
python -m station listen --port COM3 --place h10
python -m station places
```

**Report:** the largest error, the spread of each position and the difference between the first and the last zero. With *L* = 500 mm, an error of 0.5 mm in the height is 0.06°.

## 2. Range

**Question:** how far does it arrive, and how many messages are lost?

1. The base stays connected to the computer. The node goes with a USB battery.
2. Stop 5 minutes (30 messages) at 5 or 6 distances. Write down the distance, measured on a map, and the obstacles.
3. Use one name for each point: `--place 50m`.

**Report:** messages received of those sent, and the strength of the signal at each point. The result is only valid for that route.

## 3. Attacks

**Question:** does the station reject false messages?

A stored message is sent again, one byte is changed, and another key is used. The three must be rejected with their reason.
