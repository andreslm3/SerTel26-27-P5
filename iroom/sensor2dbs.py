#!/usr/bin/python3
# -*- coding: utf-8 -*-
# PARTE 1: interfaz entre IROOM (o el emulador) y la base de datos

import time
import json
import urllib3
import mysql.connector

db = mysql.connector.connect(host="localhost", user="adroom", passwd="adminroom", db="iroom")
cursor = db.cursor(buffered=True)

type_sensor = ['temperature', 'humidity', 'light', 'sound', 'motion']
colores = ['red', 'green', 'blue']
# temperatura, humedad, luz, sonido, movimiento, red, green, blue
last_value = [0, 0, 0, 0, 0, 0, 0, 0]

# IP de la máquina donde corre el emulador (o el IROOM real)
server = 'http://127.0.0.1:8000/'
http = urllib3.PoolManager()


def updateSensor(code):
    """Lee un sensor por REST y, si ha cambiado, lo guarda en la BD."""
    nombre = type_sensor[code]
    # 1) Leer el sensor con GET (el emulador responde, p. ej., {"temperature": 21})
    try:
        response = http.request('GET', server + nombre)
        data = json.loads(response.data)
        value = int(data[nombre])
    except (ValueError, KeyError, urllib3.exceptions.HTTPError):
        print('Error al leer el sensor', nombre)
        return
    # 2) Guardarlo solo si es distinto del último valor guardado
    if value != last_value[code]:
        try:
            cursor.execute("INSERT INTO sensors(nombre, valor) VALUES (%s, %s)", (nombre, value))
            db.commit()
            last_value[code] = value
            print(nombre, '=', value, '-> guardado en la BD')
        except mysql.connector.Error:
            print('Error al insertar en la base de datos')


def controlLightColor():
    """Lee el último valor de red, green y blue en la BD y, si ha cambiado, lo envía a IROOM con PUT."""
    db.commit()  # cierra la lectura anterior para ver lo que hayan escrito otros programas
    for i, color in enumerate(colores):
        try:
            cursor.execute("SELECT valor FROM sensors WHERE nombre=%s ORDER BY time DESC LIMIT 1", (color,))
            fila = cursor.fetchone()
            if fila is None:
                continue
            valor = int(fila[0])
            if valor != last_value[5 + i]:
                last_value[5 + i] = valor
                print(color + ':', valor, '-> enviado a IROOM')
                http.request('PUT', server + color + '/' + str(valor))
        except (mysql.connector.Error, urllib3.exceptions.HTTPError):
            print('Error al consultar la base de datos o conectar con IROOM')


if __name__ == "__main__":
    cursor.execute("DROP TABLE IF EXISTS sensors")
    cursor.execute("CREATE TABLE sensors(time TIMESTAMP DEFAULT CURRENT_TIMESTAMP, nombre VARCHAR(15), valor INTEGER)")
    valores_iniciales = [('temperature', 20), ('humidity', 40), ('light', 30), ('sound', 10),
                         ('motion', 0), ('red', 20), ('green', 20), ('blue', 20)]
    for nombre, valor in valores_iniciales:
        cursor.execute("INSERT INTO sensors(nombre, valor) VALUES (%s, %s)", (nombre, valor))
    db.commit()
    print('Base de datos creada, comienza la consulta de sensores')
    while True:
        for code in range(0, 5):
            updateSensor(code)
            time.sleep(1)
        controlLightColor()
