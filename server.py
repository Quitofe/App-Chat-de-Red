# server.py (REEMPLAZAR tu archivo actual con este contenido)
import socket
import threading
import json
import os
from server_discovery import DiscoveryServer

SERVER_HOST = "0.0.0.0"
SERVER_PORT = 5000
GROUPS_FILE = "groups.json"

clients = {}        # {nombre_usuario: socket}
user_sockets = {}   # {socket: nombre_usuario}
groups = {}         # {group_name: [miembro1, miembro2, ...]}

def load_groups():
    global groups
    if os.path.exists(GROUPS_FILE):
        try:
            with open(GROUPS_FILE, "r", encoding="utf-8") as f:
                groups = json.load(f)
            print(f"📂 Grupos cargados: {list(groups.keys())}")
        except Exception as e:
            print(f"[Advertencia] No se pudo cargar groups.json: {e}")
            groups = {}
    else:
        groups = {}

def save_groups():
    try:
        with open(GROUPS_FILE, "w", encoding="utf-8") as f:
            json.dump(groups, f, ensure_ascii=False, indent=2)
        print("💾 Grupos guardados.")
    except Exception as e:
        print(f"[Advertencia] No se pudo guardar groups.json: {e}")

def get_local_ip():
    """Obtiene la IP local real de la interfaz activa (Wi-Fi/Ethernet/hotspot)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

def broadcast_user_list():
    """Envía la lista de usuarios conectados a todos."""
    users = ",".join(clients.keys())
    msg = f"USERS|{users}"
    desconectados = []
    for user, sock in list(clients.items()):
        try:
            sock.send(msg.encode("utf-8"))
        except:
            desconectados.append(user)
    for u in desconectados:
        if u in clients: del clients[u]
        print(f"🔴 {u} removido (desconectado)")

# def broadcast_groups():
#     """Envía la lista de grupos (persistentes) a todos en el formato:
#        GROUPS|grupo1:miembro1,miembro2;grupo2:miembro3,miembro4
#     """
#     parts = []
#     for g, members in groups.items():
#         parts.append(f"{g}:{','.join(members)}")
#     msg = "GROUPS|" + ";".join(parts)
#     for user, sock in list(clients.items()):
#         try:
#             sock.send(msg.encode("utf-8"))
#         except:
#             print(f"[Advertencia] no se pudo enviar grupos a {user}")

def handle_client(client_socket):
    username = None
    try:
        # Primer mensaje: nombre de usuario
        username = client_socket.recv(1024).decode("utf-8").strip()
        if not username or username in clients:
            client_socket.send("ERROR|Nombre ya existe".encode("utf-8"))
            client_socket.close()
            return

        clients[username] = client_socket
        user_sockets[client_socket] = username
        print(f"🟢 {username} conectado ({len(clients)} usuarios)")

        # Notificar listas actuales a todos
        broadcast_user_list()
        # Enviar SOLO los grupos donde pertenece el usuario
        parts = []
        for g, members in groups.items():
            if username in members:
                parts.append(f"{g}:{','.join(members)}")

        msg = "GROUPS|" + ";".join(parts)
        client_socket.send(msg.encode("utf-8"))



        while True:
            data = client_socket.recv(2048).decode("utf-8")
            if not data:
                break

            # GET_USERS
            if data == "GET_USERS":
                try:
                    client_socket.send(f"USERS|{','.join(clients.keys())}".encode("utf-8"))
                except:
                    pass

            # GET_GROUPS (cliente solicita lista)
            elif data == "GET_GROUPS":
                parts = []
                for g, members in groups.items():
                    parts.append(f"{g}:{','.join(members)}")
                try:
                    client_socket.send(("GROUPS|" + ";".join(parts)).encode("utf-8"))
                except:
                    pass

            # CREATE_GROUP|group_name|user1,user2,...
            elif data.startswith("CREATE_GROUP|"):
                try:
                    _, gname, members_csv = data.split("|", 2)
                    members = [m for m in members_csv.split(",") if m]

                    # Guardar grupo (sobrescribe si existía)
                    groups[gname] = members
                    save_groups()
                    print(f"👥 Grupo creado: {gname} -> {members}")

                    # ENVIAR SOLO A LOS MIEMBROS (una vez por miembro)
                    payload = f"{gname}:{','.join(members)}"
                    for member in members:
                        if member in clients:
                            try:
                                clients[member].send(f"GROUP_CREATED|{payload}".encode("utf-8"))
                            except Exception as e:
                                print(f"[Advertencia] no se pudo notificar a {member}: {e}")

                    # Notificación al creador (si está conectado)
                    client_socket.send(f"NOTIFICATION|Grupo {gname} creado".encode("utf-8"))

                except Exception as e:
                    client_socket.send(f"ERROR|CREATE_GROUP|{e}".encode("utf-8"))

            # GROUP_MSG|group_name|mensaje
            elif data.startswith("GROUP_MSG|"):
                try:
                    _, gname, mensaje = data.split("|", 2)
                    sender = username
                    if gname not in groups:
                        client_socket.send(f"ERROR|Grupo {gname} no existe".encode("utf-8"))
                        continue
                    miembros = groups[gname]
                    # Enviar a cada miembro (si está conectado)
                    for miembro in miembros:
                        # No reenviar al que envía (evita duplicados)
                        if miembro == sender:
                            continue

                        if miembro in clients:
                            try:
                                # Enviar mensaje solo a los otros miembros
                                clients[miembro].send(
                                    f"MESSAGE|{gname}|{sender}|{mensaje}".encode("utf-8")
                                )

                                clients[miembro].send(
                                    f"NOTIFICATION|Nuevo mensaje en {gname} de {sender}".encode("utf-8")
                                )

                            except:
                                print(f"[Advertencia] no se pudo enviar a {miembro}")

                except Exception as e:
                    client_socket.send(f"ERROR|GROUP_MSG|{e}".encode("utf-8"))
                
            # DELETE_GROUP|group_name
            elif data.startswith("DELETE_GROUP|"):
                try:
                    _, gname = data.split("|", 1)

                    # Validar existencia
                    if gname not in groups:
                        client_socket.send(f"ERROR|Grupo {gname} no existe".encode("utf-8"))
                        continue

                    # Quitar el grupo
                    del groups[gname]
                    save_groups()

                    print(f"🗑️ Grupo eliminado: {gname}")

                    # Avisar SOLO a los que estaban dentro
                    for user in clients:
                        try:
                            clients[user].send(f"GROUP_DELETED|{gname}".encode("utf-8"))
                        except:
                            pass

                except Exception as e:
                    client_socket.send(f"ERROR|DELETE_GROUP|{e}".encode("utf-8"))


            # MSG|destino|mensaje -> mensajería 1:1 existente
            elif data.startswith("MSG|"):
                try:
                    _, destino, mensaje = data.split("|", 2)
                    if destino in clients:
                        try:
                            clients[destino].send(f"MESSAGE|{username}|{mensaje}".encode("utf-8"))
                            clients[destino].send(f"NOTIFICATION|Nuevo mensaje de {username}".encode("utf-8"))
                            print(f"💬 {username} -> {destino}: {mensaje}")
                        except:
                            client_socket.send(f"ERROR|No se pudo enviar a {destino}".encode("utf-8"))
                    else:
                        client_socket.send(f"ERROR|Usuario {destino} no encontrado".encode("utf-8"))
                except Exception as e:
                    client_socket.send(f"ERROR|MSG|{e}".encode("utf-8"))

            else:
                # Mensaje no reconocido (se puede ampliar)
                client_socket.send(f"ERROR|Comando desconocido".encode("utf-8"))

    except Exception as e:
        print(f"⚠️ Error con {username}: {e}")
    finally:
        if username in clients:
            del clients[username]

        if client_socket in user_sockets:
            del user_sockets[client_socket]

        # Notificar desconexión solo UNA vez
        broadcast_user_list()
        client_socket.close()


def start_server():
    load_groups()
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind((SERVER_HOST, SERVER_PORT))
    server.listen(10)
    ip_local = get_local_ip()
    print(f"🚀 Servidor YaviChat activo en {ip_local}:{SERVER_PORT}")
    # Lanzar hilo de descubrimiento
    DiscoveryServer(ip_local, SERVER_PORT)
    while True:
        sock, addr = server.accept()
        print(f"🔗 Conexión desde {addr[0]}")
        threading.Thread(target=handle_client, args=(sock,), daemon=True).start()

if __name__ == "__main__":
    start_server()
