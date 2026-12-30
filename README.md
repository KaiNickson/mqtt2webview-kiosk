# mqtt2webview-kiosk

## Why?
This project is basded on https://github.com/qwaxys/mqtt2chromium-kiosk/blob/main/mqtt2chromium-kiosk.py

The goal is to make the kiosk service more portable and no longer dependent on the heavy Chromium browser. 
The python script should work on any device that can run python and pyWebView.

The one service was made for systemd based deployments as the main test enviroments were Armbian and raspberrypiOS based

## How to use

Have at least one MQTT message send with **retain**. This way, if the device (re)boots it has an initial URL config of what to do.

Either send a single **URL**:
```
{"url":"https://hackerspace.gent"}
```
Or send multiple with a **delay** in seconds between rotation and indicate if you want it to keep **loop**ing.
```
{"url":["https://bytenight.brussels/", "https://hsbxl.be/events/byteweek/2026/bytenight/", "https://we.voidwarranties.be/DOS"], "delay": 20, "loop":1}
```


Note that the Pi's aren't as powerfull as you hope so stick to simpler webpages without video.

## Todo

- [ ] remove any hard links.
- [ ] Use virtual enviroment or package pychrome. (paho-mqtt already exists as a package)
- [ ] Make an install script or package this mess.

## How to install on Debian based systems with the XFCE DE


The following steps were tested on Armbian but this will work on any LightDM/Systemd based system

I used en_IE.UTF-8 and Timezone Europe/Brussels

You should now be logged into the desktop.

Disable any power management setting (sleep, suspend, turn off screen, ...)

Go to Applications -> Settings -> Power Manager

On the tab Display, set everything to Never.
```
sudo nano /etc/lightdm/lightdm.conf
```
Find under [Seat:*]
```
#autologin-user=
#autologin-user-timeout=0
```
Uncomment both and set it to your username.

Make sure the following python dependencies are met:
pywebview -> https://pywebview.flowrl.com/guide/
paho-mqtt

On a  based system:

```
Sudo apt install python3-pip python3-pyqt5 python3-pyqt5.qtwebchannel libqt5webkit5-dev python3-webview python3-paho-mqtt
```

Get this project in your home directory with git clone / wget or any other way.

Double check if the hardcoded paths in the systemd files (.service) are correct.

make sure the .py script is executable by the user.

Edit the MQTT credential in the python file.

if it doesn't exist yet, create the "~/.config/systemd/user/" folder.

```
cp *.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable mqtt2webview-kiosk
```

Now reboot to see if everything works as expected.