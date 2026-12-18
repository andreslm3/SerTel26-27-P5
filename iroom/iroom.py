#!/usr/bin/python3
# -*- coding: utf-8 -*-

from flask import Flask, url_for, session, render_template, Response, request, flash, redirect, abort, jsonify
from flaskext.mysql import MySQL
import json
import time


mysql = MySQL()

app = Flask(__name__)
app.config.from_object(__name__)
app.config.from_envvar('IROOM_SETTINGS', silent=True)
mysql.init_app(app)

# Nombre del sensor en la BD -> nombre que espera sensors.html
SENSORES = [('temperature', 'temperatura'), ('humidity', 'humedad'), ('light', 'luz'),
            ('sound', 'sonido'), ('motion', 'movimiento')]


def event_sensor():
    """PARTE 2a: generador SSE. Cada segundo mira el último valor de cada sensor
    en la BD y, si ha cambiado, se lo envía al navegador."""
    last_value = [None] * len(SENSORES)   # propia de cada cliente: al conectarse recibe todos los valores
    conn = mysql.connect()
    cursor = conn.cursor()
    try:
        while True:
            conn.commit()   # cierra la lectura anterior para ver los datos nuevos
            for i, (nombre_bd, tipo) in enumerate(SENSORES):
                cursor.execute("SELECT valor FROM sensors WHERE nombre=%s ORDER BY time DESC LIMIT 1", (nombre_bd,))
                fila = cursor.fetchone()
                if fila is None:
                    continue
                valor = int(fila[0])
                if valor != last_value[i]:
                    last_value[i] = valor
                    yield 'data: %s\n\n' % json.dumps({"tipo": tipo, "valor": valor})
            time.sleep(1)
    finally:   # cuando el navegador cierra la página, se cierra la conexión con la BD
        cursor.close()
        conn.close()


@app.route('/update_sensor')
def sse_request():
    if not session.get('logged_in'):
        abort(401)
    return Response(event_sensor(), mimetype='text/event-stream')


@app.route('/')
def main():
    return render_template('index.html')


@app.route('/sensors')
def sensors():
    """PARTE 2a: muestra la vista sensors.html (solo con la sesión iniciada)."""
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    return render_template('sensors.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        if request.form['username'] != app.config['USERNAME']:
            error = 'Invalid username'
        elif request.form['password'] != app.config['PASSWORD']:
            error = 'Invalid password'
        else:
            session['logged_in'] = True
            flash('Has entrado en la sesion')
            return redirect(url_for('sensors'))
    return render_template('login.html', error=error)


@app.route('/logout')
def logout():
    session.pop('logged_in', None)
    flash('Has salido de la sesion')
    return redirect(url_for('main'))


@app.route('/URL/<codigo>')
def recortador(codigo):
    """PARTE 2b: recortador de URLs. Busca el código en la tabla urls y redirige
    a su dirección. Si el código no existe, vuelve a la página de inicio."""
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    conn = mysql.connect()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT url FROM urls WHERE codigo=%s", (codigo,))
        fila = cursor.fetchone()
    finally:
        conn.close()
    if fila is None:
        flash('El código ' + codigo + ' no existe')
        return redirect(url_for('main'))
    return redirect(fila[0], code=307)


@app.route('/iluminacion')
def iluminacion():
    return render_template('iluminacion.html')


@app.route('/setcolor', methods=['GET'])
def setcolor():
    """PARTE 3: recibe por AJAX el color elegido (p. ej. '#4A453F'), lo separa en
    rojo, verde y azul y guarda los tres valores en la BD."""
    if not session.get('logged_in'):
        abort(401)
    color = request.args.get('color', '')
    if len(color) != 7 or color[0] != '#':
        return jsonify({'error': 'Color no válido'}), 400
    try:
        red = int(color[1:3], 16)     # '4A' -> 74
        green = int(color[3:5], 16)   # '45' -> 69
        blue = int(color[5:7], 16)    # '3F' -> 63
    except ValueError:
        return jsonify({'error': 'Color no válido'}), 400
    conn = mysql.connect()
    try:
        cursor = conn.cursor()
        cursor.executemany("INSERT INTO sensors(nombre, valor) VALUES (%s, %s)",
                           [('red', red), ('green', green), ('blue', blue)])
        conn.commit()
    finally:
        conn.close()
    return jsonify({'color': color, 'red': red, 'green': green, 'blue': blue})


if __name__ == '__main__':
    app.run(host='0.0.0.0', debug=True)