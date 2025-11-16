# network_client.py (REEMPLAZAR tu archivo actual con este contenido)
import socket
import threading
from kivy.clock import Clock

class NetworkClient:
    def __init__(self):
        self.socket = None
        self.connected = False
        self.message_callback = None   # callback(sender, message) para 1:1
        self.group_message_callback = None  # callback(group_name, sender, message)
        self.group_created_callback = None
        self.users_callback = None     # callback(list_of_users)
        self.groups_callback = None    # callback(dict_of_groups) -> {group: [members]}
        self.notification_callback = None

    def set_group_created_callback(self, callback):
        self.group_created_callback = callback


    def connect(self, ip, port, username, on_message, on_users_update, on_notification, on_groups=None, on_group_message=None):
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.settimeout(5)
            self.socket.connect((ip, port))
            self.socket.settimeout(None)
            # Enviar nombre de usuario
            self.socket.send(username.encode("utf-8"))
            # Configurar callbacks
            self.message_callback = on_message
            self.users_callback = on_users_update
            self.notification_callback = on_notification
            self.groups_callback = on_groups
            self.group_message_callback = on_group_message
            self.connected = True
            # Iniciar hilo de recepción
            threading.Thread(target=self._receive_loop, daemon=True).start()
            return True
        except Exception as e:
            print(f"Error de conexión: {e}")
            return False

    def _receive_loop(self):
        while self.connected and self.socket:
            try:
                data = self.socket.recv(4096).decode("utf-8")
                if not data:
                    break

                # USERS|user1,user2
                if data.startswith("USERS|"):
                    users = data.split("|", 1)[1].split(",") if "|" in data else []
                    if self.users_callback:
                        Clock.schedule_once(lambda dt: self.users_callback(users))
                
                # GROUPS|grupo1:m1,m2;grupo2:m3,m4
                elif data.startswith("GROUPS|"):
                    body = data.split("|", 1)[1]
                    grupos = {}
                    if body.strip():
                        for item in body.split(";"):
                            if ":" in item:
                                gname, members_csv = item.split(":", 1)
                                miembros = [m for m in members_csv.split(",") if m.strip()]
                                grupos[gname] = miembros
                    if self.groups_callback:
                        Clock.schedule_once(lambda dt: self.groups_callback(grupos))

                # GROUP_CREATED|grupo:miembro1,miembro2
                elif data.startswith("GROUP_CREATED|"):
                    body = data.split("|", 1)[1]
                    # body = "grupo:miembro1,miembro2"
                    if ":" in body:
                        gname, members_csv = body.split(":", 1)
                        members = [m for m in members_csv.split(",") if m]
                    else:
                        gname = body
                        members = []
                    # Llamar callback específico si existe (grupo creado)
                    if self.group_created_callback:
                        # enviar (group_name, members)
                        Clock.schedule_once(lambda dt: self.group_created_callback(gname, members))
                    # También actualizar groups_callback si está definido (merge parcial)
                    if self.groups_callback:
                        Clock.schedule_once(lambda dt: self.groups_callback({gname: members}))

                # MESSAGE|<maybe_group_or_sender>|<maybe_sender>|<message>
                elif data.startswith("MESSAGE|"):
                    parts = data.split("|", 3)
                    # Could be MESSAGE|sender|message  (old 1:1)
                    # Or MESSAGE|group_name|sender|message (group)
                    if len(parts) == 3:
                        _, sender, message = parts
                        if self.message_callback:
                            Clock.schedule_once(lambda dt: self.message_callback(sender, message))
                    elif len(parts) == 4:
                        _, group_name, sender, message = parts
                        if self.group_message_callback:
                            Clock.schedule_once(lambda dt: self.group_message_callback(group_name, sender, message))
                        else:
                            # fallback to message_callback (shows as from group)
                            if self.message_callback:
                                Clock.schedule_once(lambda dt: self.message_callback(f"{group_name}:{sender}", message))
                # CREATE_GROUP_OK|grupo1
                elif data.startswith("CREATE_GROUP_OK|"):
                    group_name = data.split("|", 1)[1]
                    if self.group_created_callback:
                        Clock.schedule_once(lambda dt: self.group_created_callback(group_name))

                # NOTIFICATION|
                elif data.startswith("NOTIFICATION|"):
                    notification = data.split("|", 1)[1]
                    if self.notification_callback:
                        Clock.schedule_once(lambda dt: self.notification_callback(notification))

                # ERROR|...
                elif data.startswith("ERROR|"):
                    # Could handle errors if desired
                    print("Server error:", data)

                else:
                    # Desconocido
                    print("Recibido:", data)
                

            except socket.timeout:
                continue
            except Exception as e:
                print(f"Error en receive_loop: {e}")
                break
        self.connected = False
    

    def send_message(self, target_user, message):
        if self.connected and self.socket:
            try:
                self.socket.send(f"MSG|{target_user}|{message}".encode("utf-8"))
                return True
            except Exception as e:
                print(f"Error enviando mensaje: {e}")
                return False
        return False

    def send_group_message(self, group_name, message):
        if self.connected and self.socket:
            try:
                self.socket.send(f"GROUP_MSG|{group_name}|{message}".encode("utf-8"))
                return True
            except Exception as e:
                print(f"Error enviando mensaje a grupo: {e}")
                return False
        return False

    def create_group(self, group_name, members):
        if self.connected and self.socket:
            try:
                members_csv = ",".join(members)
                self.socket.send(f"CREATE_GROUP|{group_name}|{members_csv}".encode("utf-8"))
                return True
            except Exception as e:
                print(f"Error creando grupo: {e}")
                return False
        return False

    def request_users(self):
        if self.connected and self.socket:
            try:
                self.socket.send(b"GET_USERS")
                return True
            except Exception as e:
                print(f"Error solicitando usuarios: {e}")
                return False
        return False

    def request_groups(self):
        if self.connected and self.socket:
            try:
                self.socket.send(b"GET_GROUPS")
                return True
            except Exception as e:
                print(f"Error solicitando grupos: {e}")
                return False
        return False

    def disconnect(self):
        self.connected = False
        if self.socket:
            try:
                self.socket.close()
            except:
                pass
        self.socket = None

    def delete_group(self, group_name):
        try:
            self.sock.sendall(f"DELETE_GROUP|{group_name}".encode())
            return True
        except:
            return False

