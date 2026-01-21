import socket
import struct
import threading

# Corrected Classic Protocol Packet Lengths
PACKET_SIZES = {
    0x00: 131, 0x01: 1,   0x02: 1,   0x03: 1027,
    0x04: 7,   0x05: 9,   0x06: 8,   0x07: 74,  
    0x08: 10,  0x09: 7,   0x0a: 5,   0x0b: 8,   
    0x0c: 2,   0x0d: 66,  0x0e: 65
}

class Player:
    def __init__(self, pid, name=""):
        self.id = pid
        self.name = name
        self.position = (0, 0, 0)

class MinecraftBot:
    def __init__(self, host, port, username, mppass=""):
        self.host = host
        self.port = port
        self.username = username
        self.mppass = mppass
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.running = False
        self.handlers = {}
        self.players = {}

    def on(self, event, callback):
        self.handlers[event] = callback

    def trigger(self, event, *args):
        if event in self.handlers:
            self.handlers[event](*args)

    def connect(self):
        try:
            self.sock.connect((self.host, self.port))
            self.send_login()
            self.running = True
            threading.Thread(target=self.listen_loop, daemon=True).start()
            print(f"Connected to {self.host}")
        except Exception as e:
            print(f"Connection failed: {e}")

    def send_login(self):
        name = self.username.encode("ascii").ljust(64, b" ")
        key = self.mppass.encode("ascii").ljust(64, b" ")
        packet = struct.pack(">BB64s64sB", 0x00, 0x07, name, key, 0x00)
        self.sock.sendall(packet)

    def listen_loop(self):
        buffer = b""
        while self.running:
            try:
                chunk = self.sock.recv(4096)
                if not chunk: break
                buffer += chunk

                while buffer:
                    pid = buffer[0]
                    if pid not in PACKET_SIZES:
                        # Critical: If we hit an unknown byte, the buffer is desynced.
                        buffer = buffer[1:] 
                        continue
                    
                    size = PACKET_SIZES[pid]
                    if len(buffer) < size: break
                    
                    packet = buffer[:size]
                    buffer = buffer[size:]
                    self.handle_packet(pid, packet)
            except: break

    def handle_packet(self, pid, data):
        if pid == 0x01: # Keep-alive Ping
            self.sock.sendall(b"\x01")

        elif pid == 0x00: # Server ID
            name = data[2:66].strip().decode('ascii', 'ignore')
            print(f"Server: {name}")

        elif pid == 0x04: # Level Finalize (Ready to spawn)
            print("Map loaded. Ready.")
            self.trigger("ready")

        elif pid == 0x07: # Spawn Player
            p_id, name, x, y, z, _, _ = struct.unpack(">Bb64shhhBB", data)
            p_obj = Player(p_id, name.strip().decode('ascii', 'ignore'))
            p_obj.position = (x/32, y/32, z/32)
            self.players[p_id] = p_obj
            self.trigger("join", p_obj)
        
        elif pid == 0x06: # Set Block
            x, y, z, b_type = struct.unpack(">xhhhB", data)
            self.trigger("place", (x, y, z), b_type)

        elif pid == 0x0c: # Despawn
            p_id = data[1]
            if p_id in self.players:
                p_obj = self.players.pop(p_id)
                self.trigger("leave", p_obj)

        elif pid == 0x0d: # Chat
            p_id = data[1]
            msg = data[2:66].strip().decode("ascii", "ignore")
            self.trigger("chat", self.players.get(p_id), msg)

        elif pid == 0x0e: # Kick
            reason = data[1:65].strip().decode()
            self.trigger("kick", reason)
            print(f"Kicked: {reason}")
            self.disconnect()

    def chat(self, message):
        msg = message.encode("ascii").ljust(64, b" ")
        self.sock.sendall(struct.pack(">BB64s", 0x0d, 0xff, msg))

    def place_block(self, x, y, z, block_type, mode=0x01):
        packet = struct.pack(">BhhhBB", 0x05, x, y, z, mode, block_type)
        self.sock.sendall(packet)

    def disconnect(self):
        self.running = False
        try: self.sock.close()
        except: pass