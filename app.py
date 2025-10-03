import os
import json
import sqlite3
import uuid
from datetime import datetime, timedelta
from flask import Flask, request, jsonify
from threading import Thread
import sys

app = Flask(__name__)

DB_FILE = 'licenses.db'

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS licenses (
            key TEXT PRIMARY KEY,
            bound_ip TEXT,
            expires TEXT,
            duration TEXT,
            created TEXT
        )
    ''')
    conn.commit()
    conn.close()

def generate_license_key():
    return str(uuid.uuid4()).upper()

def calculate_expiry(duration):
    now = datetime.now()
    if duration == 'lifetime':
        return '9999-12-31 23:59:59'
    elif duration == '1year':
        return (now + timedelta(days=365)).strftime('%Y-%m-%d %H:%M:%S')
    elif duration == '6months':
        return (now + timedelta(days=182)).strftime('%Y-%m-%d %H:%M:%S')
    elif duration == '3months':
        return (now + timedelta(days=91)).strftime('%Y-%m-%d %H:%M:%S')
    elif duration == '1month':
        return (now + timedelta(days=30)).strftime('%Y-%m-%d %H:%M:%S')
    else:
        return (now + timedelta(days=30)).strftime('%Y-%m-%d %H:%M:%S')

@app.route('/validate', methods=['GET'])
def validate_license():
    key = request.args.get('key', '').strip()
    ip = request.args.get('ip', '').strip()
    
    if not key or not ip:
        return jsonify({'valid': False, 'error': 'Missing key or ip parameter'}), 400
    
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('SELECT bound_ip, expires FROM licenses WHERE key = ?', (key,))
    result = c.fetchone()
    conn.close()
    
    if not result:
        return jsonify({'valid': False, 'error': 'License key not found'})
    
    bound_ip, expires = result
    
    if bound_ip and bound_ip != ip:
        return jsonify({'valid': False, 'bound_ip': bound_ip, 'error': 'IP mismatch'})
    
    if not bound_ip:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        c.execute('UPDATE licenses SET bound_ip = ? WHERE key = ?', (ip, key))
        conn.commit()
        conn.close()
        bound_ip = ip
    
    if expires != '9999-12-31 23:59:59':
        expiry_date = datetime.strptime(expires, '%Y-%m-%d %H:%M:%S')
        if datetime.now() > expiry_date:
            return jsonify({'valid': False, 'bound_ip': bound_ip, 'expires': expires, 'error': 'License expired'})
    
    return jsonify({'valid': True, 'bound_ip': bound_ip, 'expires': expires})

def console_commands():
    while True:
        try:
            cmd = input('> ').strip()
            parts = cmd.split()
            
            if not parts:
                continue
            
            if parts[0] == 'gen-license':
                if len(parts) < 2:
                    print('Usage: gen-license <1month|3months|6months|1year|lifetime>')
                    continue
                
                duration = parts[1]
                valid_durations = ['1month', '3months', '6months', '1year', 'lifetime']
                
                if duration not in valid_durations:
                    print(f'Invalid duration. Must be one of: {", ".join(valid_durations)}')
                    continue
                
                key = generate_license_key()
                expires = calculate_expiry(duration)
                created = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                
                conn = sqlite3.connect(DB_FILE)
                c = conn.cursor()
                c.execute('INSERT INTO licenses (key, bound_ip, expires, duration, created) VALUES (?, ?, ?, ?, ?)',
                         (key, None, expires, duration, created))
                conn.commit()
                conn.close()
                
                print(f'\n✓ License generated successfully!')
                print(f'  Key: {key}')
                print(f'  Duration: {duration}')
                print(f'  Expires: {expires}')
                print(f'  Created: {created}\n')
            
            elif parts[0] == 'check-license':
                if len(parts) < 2:
                    print('Usage: check-license <key>')
                    continue
                
                key = parts[1]
                
                conn = sqlite3.connect(DB_FILE)
                c = conn.cursor()
                c.execute('SELECT bound_ip, expires, duration, created FROM licenses WHERE key = ?', (key,))
                result = c.fetchone()
                conn.close()
                
                if not result:
                    print(f'✗ License key not found: {key}\n')
                    continue
                
                bound_ip, expires, duration, created = result
                
                print(f'\n✓ License found!')
                print(f'  Key: {key}')
                print(f'  Bound IP: {bound_ip if bound_ip else "Not bound yet"}')
                print(f'  Duration: {duration}')
                print(f'  Expires: {expires}')
                print(f'  Created: {created}')
                
                if expires != '9999-12-31 23:59:59':
                    expiry_date = datetime.strptime(expires, '%Y-%m-%d %H:%M:%S')
                    if datetime.now() > expiry_date:
                        print(f'  Status: EXPIRED')
                    else:
                        print(f'  Status: ACTIVE')
                else:
                    print(f'  Status: LIFETIME')
                print()
            
            elif parts[0] == 'help':
                print('\nAvailable commands:')
                print('  gen-license <duration>  - Generate a new license key')
                print('                            Durations: 1month, 3months, 6months, 1year, lifetime')
                print('  check-license <key>     - Check license status')
                print('  help                    - Show this help message')
                print('  exit                    - Stop the server\n')
            
            elif parts[0] == 'exit':
                print('Shutting down...')
                os._exit(0)
            
            else:
                print(f'Unknown command: {parts[0]}. Type "help" for available commands.')
        
        except Exception as e:
            print(f'Error: {e}')

if __name__ == '__main__':
    init_db()
    print('\n===========================================')
    print('  AegisShield License API Server')
    print('  Author: MI4CID')
    print('===========================================\n')
    port = int(os.environ.get('PORT', 8080))
    print(f'Server starting on port {port}...')
    print('Type "help" for available commands.\n')
    
    console_thread = Thread(target=console_commands, daemon=True)
    console_thread.start()
    
    app.run(host='0.0.0.0', port=port, debug=False)
