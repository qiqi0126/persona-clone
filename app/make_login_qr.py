# -*- coding: utf-8 -*-
import sys
import qrcode

if len(sys.argv) >= 3:
    qrcode.make(sys.argv[1]).save(sys.argv[2])
    print('saved', sys.argv[2])
else:
    print('usage: make_login_qr.py URL OUT.png')
