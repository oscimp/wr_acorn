#!/usr/bin/env python3

import serial
import argparse
import time
import numpy as np
from matplotlib import pyplot as plt

device = '/dev/ttyUSB1'
baudrate = 115200

def ask(s, cmd):
    s.write(b'\n')
    s.flush()
    time.sleep(0.1)
    s.reset_input_buffer()
    for c in f'{cmd}\n':
        s.write(c.encode())
        print(c, end='')
        time.sleep(0.05)
    return s.read_until(b'> ').decode()

def read_lut(s, lut_addr=0xf0000000):
    r = ask(s, f'mem_read {lut_addr} {112*4}')
    print(r)
    m = np.array(sum(list(map(lambda l: list(map(lambda x: int(x, 16), l.split()[1:17])), r.split('\n')[2:-1])), start=[]))
    l = m[0::4] + 0x100 * m[1::4] + 0x10000*m[2::4] + 0x1000000*m[3::4]
    l = l / 2**24
    return l

def write_lut(s, l, lut_addr=0xf0000000):
    for i, c in enumerate(l):
        ask(s, f'mem_write {lut_addr + 4*i} {int(round(c*2**24))}')

def read_lut_map_csr_csv(filename):
    f = 'csr_base,clocking_sd_lut_mem'
    with open(filename) as file:
        r = file.read()
        for l in r.split('\n'):
            if l.startswith(f):
                return int(l.split(',')[2])

def get_trace(filename):
    r = open(filename, 'r').read()
    b, r = r.split('TIC ', maxsplit=1)
    r = r.split('\n', maxsplit=1)[1]
    r = r.split(';', maxsplit=1)[0]
    r = r.strip()
    r = r.split()
    r = list(map(float, r))

    return np.array(r)

def find_steps(arr, min_stable=2000, thr=8e-12):
    a = 0
    b = 1
    while b < len(arr):
        m = arr[a]
        while b-a <= min_stable or (b < len(arr) and abs(arr[b] - m) < thr):
            b += 1
            if b-a == min_stable:
                m = np.mean(arr[a:b])
        if b - a > 10:
            yield np.mean(arr[a:b-10]), b - 10 - a
        a = b + 9
        b += 10

def steps_to_lut(steps, n=112, inv_dir=False):
    p = np.array([x[0] for x in steps])
    d = p[1:] - p[:-1]
    if inv_dir:
        d = p[:-1] - p[1:]
    lut = np.array([np.mean(d[s::n]) for s in range(n)])
    if inv_dir:
        lut = lut[::-1]
    lut *= n / np.sum(lut)
    return lut

def lut_from_trace(filename, stop=-1, inv=False):
    return steps_to_lut(find_steps(get_trace(filename)[:stop]), inv_dir=inv)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('-D', '--device', metavar='TTY', default=device)
    parser.add_argument('--csr', metavar='CSR.csv')
    parser.add_argument('--addr', metavar='LUT_ADDR', default=0xf00000000)
    parser.add_argument('-l', '--load', metavar='CALIB_FILE')
    parser.add_argument('-L', '--load-tim', metavar='TIM_FILE')
    parser.add_argument('-d', '--dump', metavar='CALIB_FILE')
    
    args = parser.parse_args()
    
    if not args.addr:
        addr = read_lut_map_csr_csv(args.csr)
    else:
        addr = args.addr

    s = serial.Serial(args.device, baudrate=baudrate)
    if args.dump:
        lut = read_lut(s, addr)
        open(args.dump, 'w').write('\n'.join(lut))

    if args.load:
        write_lut(s, map(float, open(args.load).read().split()), addr)
    
    if args.load_tim:
        l = lut_from_trace(args.load_tim)
        write_lut(s, map(float, l), addr)

if __name__ == '__main__':
    main()
