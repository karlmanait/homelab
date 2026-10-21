import os
import signal
import sys
import time

from prometheus_client import Counter, Gauge, start_http_server
from smbus2 import SMBus, i2c_msg

I2C_BUS = int(os.environ.get("I2C_BUS", "1"))
TEMPERATURE_OFFSET = float(os.environ.get("TEMPERATURE_OFFSET", "0"))
PORT = 9123
ADDRESS = 0x62

# SCD4x commands (Sensirion SCD4x datasheet)
START_PERIODIC_MEASUREMENT = 0x21B1
STOP_PERIODIC_MEASUREMENT = 0x3F86
GET_DATA_READY_STATUS = 0xE4B8
READ_MEASUREMENT = 0xEC05

co2 = Gauge("scd40_co2_ppm", "CO2 concentration in ppm")
temperature = Gauge("scd40_temperature_celsius", "Temperature in degrees Celsius")
humidity = Gauge("scd40_humidity_percent", "Relative humidity in percent")
read_errors = Counter("scd40_read_errors", "Failed reads from the SCD40")


def crc8(data):
    crc = 0xFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = ((crc << 1) ^ 0x31) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc


def send(bus, command):
    bus.i2c_rdwr(i2c_msg.write(ADDRESS, [command >> 8, command & 0xFF]))


def read_words(bus, command, count):
    send(bus, command)
    time.sleep(0.001)
    msg = i2c_msg.read(ADDRESS, count * 3)
    bus.i2c_rdwr(msg)
    raw = list(msg)
    words = []
    for i in range(0, len(raw), 3):
        if crc8(raw[i : i + 2]) != raw[i + 2]:
            raise ValueError("CRC mismatch")
        words.append(raw[i] << 8 | raw[i + 1])
    return words


def main():
    bus = SMBus(I2C_BUS)

    def shutdown(*_):
        send(bus, STOP_PERIODIC_MEASUREMENT)
        sys.exit(0)

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)

    # the sensor may still be measuring from a previous run
    send(bus, STOP_PERIODIC_MEASUREMENT)
    time.sleep(0.5)
    send(bus, START_PERIODIC_MEASUREMENT)

    start_http_server(PORT)
    print(f"Serving SCD40 metrics on :{PORT} (i2c bus {I2C_BUS})")

    while True:
        # a new measurement is available every 5s
        time.sleep(5)
        try:
            if read_words(bus, GET_DATA_READY_STATUS, 1)[0] & 0x07FF == 0:
                continue
            co2_raw, temperature_raw, humidity_raw = read_words(bus, READ_MEASUREMENT, 3)
        except (OSError, ValueError) as e:
            print(f"Read failed: {e}")
            read_errors.inc()
            continue
        # raw values are 16-bit (0..65535) scaled linearly over the sensor range,
        # temperature -45..130 C and humidity 0..100 % (SCD4x datasheet, read_measurement)
        co2.set(co2_raw)
        temperature.set(-45 + 175 * temperature_raw / 65535 - TEMPERATURE_OFFSET)
        humidity.set(100 * humidity_raw / 65535)


if __name__ == "__main__":
    main()
