
import threading
from kivy.config import Config
from kivy.metrics import dp

Config.set('kivy', 'keyboard_mode', 'system')  
Config.set('graphics', 'multisamples', '0')   

from kivymd.app import MDApp
from kivy.uix.screenmanager import ScreenManager, Screen
from kivymd.uix.boxlayout import MDBoxLayout, BoxLayout
from kivymd.uix.scrollview import MDScrollView
from kivymd.uix.label import MDLabel
from kivymd.uix.button import MDRaisedButton, MDFlatButton
from kivymd.uix.textfield import MDTextField
from kivymd.uix.list import MDList, OneLineListItem
from kivymd.uix.dialog import MDDialog
from kivy.clock import Clock
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.textinput import TextInput
from kivy.uix.popup import Popup
from kivy.uix.button import Button


from client_discovery import DiscoveryClient
from network_client import NetworkClient

from kivymd.uix.selectioncontrol import MDCheckbox
from kivymd.uix.list import OneLineAvatarIconListItem, IconLeftWidget



# Pantalla: Inicio

class InicioScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.md_bg_color = [0.08, 0.09, 0.12, 1]

        root_scroll = MDScrollView(size_hint=(1, 1))
        self.add_widget(root_scroll)

        anchor = AnchorLayout(anchor_y="center", anchor_x="center", size_hint=(1, 1))
        root_scroll.add_widget(anchor)

        content = MDBoxLayout(
            orientation="vertical",
            spacing=dp(20),
            padding=dp(24),
            size_hint=(0.94, None),
            adaptive_height=True,
        )
        anchor.add_widget(content)

        # Título y subtítulo
        content.add_widget(MDLabel(
            text="💬 YaviChat",
            halign="center",
            font_style="H4",
            theme_text_color="Custom",
            text_color=[0.2, 0.7, 1, 1],
            size_hint_y=None,
            height=dp(48),
        ))
        content.add_widget(MDLabel(
            text="Chat en Red Local",
            halign="center",
            font_style="Subtitle1",
            theme_text_color="Custom",
            text_color=[0.8, 0.8, 1, 0.9],
            size_hint_y=None,
            height=dp(28),
        ))

        # Formulario (alto adaptable)
        form = MDBoxLayout(orientation="vertical", spacing=dp(16), size_hint=(1, None), adaptive_height=True)

        self.nombre_input = MDTextField(
            hint_text="👤 Tu nombre",
            mode="rectangle",
            size_hint=(1, None),
            height=dp(56),
            font_size="18sp",
        )
        form.add_widget(self.nombre_input)

        self.carrera_input = MDTextField(
            hint_text="🎓 Tu carrera",
            mode="rectangle",
            size_hint=(1, None),
            height=dp(56),
            font_size="18sp",
        )
        form.add_widget(self.carrera_input)
        content.add_widget(form)

        # Botón grande y ancho (sin forzar altura de pantalla)
        content.add_widget(MDRaisedButton(
            text="CONTINUAR",
            md_bg_color=[0.2, 0.6, 1, 1],
            size_hint=(1, None),
            height=dp(50),
            font_size="18sp",
            on_release=self.validar_datos,
        ))

    def validar_datos(self, *args):
        nombre = self.nombre_input.text.strip()
        carrera = self.carrera_input.text.strip()
        if not nombre:
            return self._error("Por favor ingresa tu nombre")
        if not carrera:
            return self._error("Por favor ingresa tu carrera")

        app = MDApp.get_running_app()
        app.nombre_usuario = nombre
        app.carrera_usuario = carrera
        self.manager.current = "lista"

    def _error(self, msg):
        dlg = MDDialog(
            title="Error",
            text=msg,
            buttons=[MDFlatButton(text="OK", on_release=lambda x: dlg.dismiss())],
            size_hint=(0.86, None),
        )
        dlg.open()



# Pantalla: Lista de usuarios
class ListaUsuariosScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.usuarios_actuales = []
        self.grupos_actuales = {}


        root = MDBoxLayout(orientation="vertical", padding=dp(12), spacing=dp(12))
        self.add_widget(root)
        header = MDBoxLayout(size_hint_y=None, height=dp(56), spacing=dp(8))
        self.btn_volver = MDFlatButton(
            text="←",
            theme_text_color="Custom",
            text_color=[1, 1, 1, 1],
            size_hint=(None, None),
            size=(dp(44), dp(44)),
            font_size="18sp",
            on_release=self.volver,
        )
        header.add_widget(self.btn_volver)

        header.add_widget(MDFlatButton(
            text="+",
            theme_text_color="Custom",
            text_color=[1, 1, 1, 1],
            size_hint=(None, None),
            size=(dp(44), dp(44)),
            font_size="24sp",
            on_release=lambda x: self.abrir_crear_grupo()
        ))


        header.add_widget(MDLabel(
            text="👥 Usuarios Conectados",
            halign="center",
            font_style="H6",
            theme_text_color="Custom",
            text_color=[1, 1, 1, 1],
        ))
        root.add_widget(header)

        self.estado = MDLabel(
            text="Buscando servidor...",
            halign="center",
            theme_text_color="Secondary",
            size_hint_y=None,
            height=dp(28),
            font_size="15sp",
        )
        root.add_widget(self.estado)

        self.scroll = MDScrollView()
        self.contenedor = MDList()
        self.scroll.add_widget(self.contenedor)
        root.add_widget(self.scroll)

        acciones = MDBoxLayout(size_hint_y=None, height=dp(56), spacing=dp(10))
        acciones.add_widget(MDFlatButton(
            text="VOLVER",
            theme_text_color="Custom",
            text_color=[1, 1, 1, 1],
            on_release=self.volver,
        ))
        acciones.add_widget(MDRaisedButton(
            text="ACTUALIZAR",
            md_bg_color=[0.2, 0.6, 1, 1],
            on_release=self.actualizar_lista,
        ))
        root.add_widget(acciones)

        self.discovery = None
        self.notification_count = {}

    def on_enter(self):
        self.estado.text = "🔍 Buscando servidor..."
        self.buscar_servidor()

    def buscar_servidor(self):
        self.discovery = DiscoveryClient()
        Clock.schedule_once(lambda dt: threading.Thread(target=self._buscar_thread, daemon=True).start())

    def _buscar_thread(self):
        self.discovery.found.wait(timeout=10)
        if self.discovery.server_ip:
            Clock.schedule_once(lambda dt: self._conectar())
        else:
            Clock.schedule_once(lambda dt: setattr(self.estado, "text", "❌ Servidor no encontrado"))

    def _conectar(self):
        app = MDApp.get_running_app()
        ok = app.network_client.connect(
            self.discovery.server_ip,
            self.discovery.server_port,
            app.nombre_usuario,
            self.on_message_received,      # 1:1 mensajes
            self.on_users_updated,         # usuarios conectados
            self.on_notification_received, # notificaciones
            self.on_groups_updated,        # ← este recibe GROUPS|
            self.on_group_message          # ← este recibe mensajes de grupo
        )
        if ok:
            self.estado.text = "🟢 Conectado"
            app.network_client.set_group_created_callback(self.on_group_created)
            app.network_client.request_users()
            app.network_client.request_groups()
        else:
            self.estado.text = "❌ Error de conexión"

    

    def on_message_received(self, sender, message):
        self.notification_count[sender] = self.notification_count.get(sender, 0) + 1
        old = self.estado.text
        self.estado.text = f"📩 Mensaje de {sender}"
        Clock.schedule_once(lambda dt: setattr(self.estado, "text", old), 2)

    def on_notification_received(self, note):
        self.estado.text = f"🔔 {note}"

    def on_users_updated(self, usuarios):
        self.usuarios_actuales = usuarios
        Clock.schedule_once(lambda dt: self.pintar_lista_completa())

        # Actualiza también la pantalla de crear grupo
        app = MDApp.get_running_app()
        crear = app.root.get_screen("crear_grupo")
        crear.actualizar_lista_usuarios(usuarios)



    def _pintar(self, usuarios):
        self.contenedor.clear_widgets()
        app = MDApp.get_running_app()
        for u in usuarios:
            if u and u != app.nombre_usuario:
                n = self.notification_count.get(u, 0)
                txt = f"{u} 📩{n}" if n > 0 else u
                self.contenedor.add_widget(OneLineListItem(
                    text=txt,
                    on_release=lambda x, dest=u: self.ir_chat(dest),
                ))

    def on_group_message(self, group_name, sender, message):
        print(f"[MENSAJE GRUPO] {group_name} - {sender}: {message}")


    def actualizar_lista(self, _):
        self.estado.text = "Actualizando..."
        if getattr(self, "discovery", None):
            self.discovery.found.clear()
        self.buscar_servidor()

    def ir_chat(self, usuario_destino):
        app = MDApp.get_running_app()
        app.usuario_destino = usuario_destino
        if usuario_destino in self.notification_count:
            self.notification_count[usuario_destino] = 0
        self.manager.current = "chat"

    def volver(self, _):
        self.manager.current = "inicio"

    def abrir_crear_grupo(self):
        # Abre la pantalla donde se listan los usuarios
        self.manager.current = "crear_grupo"

    def on_group_created(self, group_name, members):
        # """
        # Callback llamado por NetworkClient cuando llega GROUP_CREATED.
        # Parámetros:
        #   - group_name: str
        #   - members: list[str]
        # """
        print("Grupo creado (callback):", group_name, members)
        # Actualizar diccionario local de grupos
        self.grupos_actuales[group_name] = members
        # Repintar la lista (muestra grupos a los que pertenezca el usuario)
        Clock.schedule_once(lambda dt: self.pintar_lista_completa())



    def on_groups_updated(self, groups_dict):
        self.grupos_actuales = groups_dict
        Clock.schedule_once(lambda dt: self.pintar_lista_completa())

    def pintar_lista_completa(self):
        self.contenedor.clear_widgets()
        app = MDApp.get_running_app()
        yo = app.nombre_usuario

        # --- GRUPOS PRIMERO ---
        for grupo, miembros in self.grupos_actuales.items():
            if yo in miembros:

                # ITEM CON BOTÓN DE ELIMINAR
                item = OneLineAvatarIconListItem(
                    text=f"📁 {grupo} ({len(miembros)})",
                    on_release=lambda x, g=grupo: self.ir_chat_grupo(g)
                )

                # Ícono eliminar
                icon = IconLeftWidget(
                    icon="delete",
                    on_release=lambda x, g=grupo: self.confirmar_eliminar_grupo(g)
                )
                item.add_widget(icon)

                self.contenedor.add_widget(item)

        # --- USUARIOS LUEGO ---
        for u in self.usuarios_actuales:
            if u and u != yo:
                self.contenedor.add_widget(OneLineListItem(
                    text=u,
                    on_release=lambda x, dest=u: self.ir_chat(dest)
                ))

    def confirmar_eliminar_grupo(self, grupo):
        layout = BoxLayout(orientation='vertical', spacing=10, padding=10)

        btn_ok = Button(text="Eliminar", size_hint_y=None, height=40)
        btn_cancel = Button(text="Cancelar", size_hint_y=None, height=40)

        btn_ok.bind(on_release=lambda x: self.eliminar_grupo(grupo))
        
        popup = Popup(
            title=f"Eliminar grupo '{grupo}'",
            content=BoxLayout(orientation="vertical", children=[btn_ok, btn_cancel]),
            size_hint=(0.7, 0.3)
        )

        btn_cancel.bind(on_release=lambda x: popup.dismiss())
        btn_ok.bind(on_release=lambda x: popup.dismiss())

        popup.open()

    def eliminar_grupo(self, grupo):
        app = MDApp.get_running_app()

        ok = app.network_client.delete_group(grupo)

        if ok:
            print(f"Grupo '{grupo}' eliminado")
            app.network_client.request_groups()
        else:
            print("Error al eliminar grupo")


    def ir_chat_grupo(self, grupo):
        app = MDApp.get_running_app()
        app.grupo_actual = grupo
        self.manager.current = "chat_grupo"

    def pedir_nombre_grupo(self):
        layout = BoxLayout(orientation='vertical', spacing=10, padding=10)

        self.nombre_grupo_input = TextInput(
            hint_text="Nombre del grupo",
            multiline=False
        )

        btn_ok = Button(text="Crear", size_hint_y=None, height=40)
        btn_ok.bind(on_release=self.confirmar_nombre_grupo)

        layout.add_widget(self.nombre_grupo_input)
        layout.add_widget(btn_ok)

        self.popup_nombre = Popup(
            title="Crear grupo",
            content=layout,
            size_hint=(0.7, 0.4)
        )

        self.popup_nombre.open()

    def confirmar_nombre_grupo(self, *args):
        nombre = self.nombre_grupo_input.text.strip()

        if nombre:
            self.popup_nombre.dismiss()
            self.crear_grupo(nombre)

    def crear_grupo(self, *_):
        if not self.selected:
            print("Debe seleccionar mínimo 1 usuario")
            return

        self.pedir_nombre_grupo()



# ---------------- 
# Crear grupo 
# ----------------

class CreateGroupScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.selected = set()
        root = MDBoxLayout(orientation="vertical", padding=dp(10), spacing=dp(10))
        self.add_widget(root)

        header = MDBoxLayout(size_hint_y=None, height=dp(56), spacing=dp(8))
        header.add_widget(MDFlatButton(text="←", theme_text_color="Custom",
        text_color=[1,1,1,1], size_hint=(None,None),
        size=(dp(44), dp(44)), on_release=self.volver))
        header.add_widget(MDLabel(text="Crear Grupo", halign="center", font_style="H6",
        theme_text_color="Custom", text_color=[1,1,1,1]))
        root.add_widget(header)

        self.info = MDLabel(text="Selecciona usuarios para el grupo", halign="center",
                            size_hint_y=None, height=dp(28))
        root.add_widget(self.info)

        self.scroll = MDScrollView()
        self.lista = MDList()
        self.scroll.add_widget(self.lista)
        root.add_widget(self.scroll)
        self.usuarios_seleccionados = set()


        acciones = MDBoxLayout(size_hint_y=None, height=dp(56), spacing=dp(8))
        acciones.add_widget(MDFlatButton(text="CANCELAR", on_release=self.volver))
        acciones.add_widget(MDRaisedButton(text="CREAR GRUPO",
                                            on_release=lambda x: self.pedir_nombre_grupo()))
        root.add_widget(acciones)

    def actualizar_lista_usuarios(self, usuarios):
        self.pintar_usuarios(usuarios)


    def on_enter(self):
        self.selected = set()  # ← limpia selección anterior
        app = MDApp.get_running_app()
        app.network_client.request_users()

    def pintar_usuarios(self, usuarios):
        self.lista.clear_widgets()
        self.selected = set()

        app = MDApp.get_running_app()
        yo = app.nombre_usuario

        for u in usuarios:
            if not u or u == yo:
                continue

            item = OneLineAvatarIconListItem(text=u)
            chk = IconLeftWidget(icon="checkbox-blank-outline")
            item.add_widget(chk)

            def toggle(x, username=u, widget=chk):
                if username in self.selected:
                    self.selected.remove(username)
                    widget.icon = "checkbox-blank-outline"
                else:
                    self.selected.add(username)
                    widget.icon = "checkbox-marked"

            item.bind(on_release=toggle)
            self.lista.add_widget(item)


    def crear_grupo(self, nombre_grupo):
        app = MDApp.get_running_app()

        # Miembros = tú + seleccionados
        miembros = [app.nombre_usuario] + list(self.selected)

        if len(miembros) < 2:
            print("Debes seleccionar mínimo 1 usuario")
            return

        ok = app.network_client.create_group(nombre_grupo, miembros)

        if ok:
            print("Grupo creado correctamente")
            app.network_client.request_groups()
            self.manager.current = "lista"
        else:
            print("ERROR al crear el grupo")



    def actualizar_lista_usuarios(self, usuarios):
        # eliminar duplicados y ordenar
        usuarios_limpios = sorted(set(usuarios))
        self.pintar_usuarios(usuarios_limpios)

    def volver(self, _=None):
        self.manager.current = "lista"

    def pedir_nombre_grupo(self):
        layout = BoxLayout(orientation='vertical', spacing=10, padding=10)

        self.nombre_grupo_input = TextInput(
            hint_text="Nombre del grupo",
            multiline=False
        )

        btn_ok = Button(text="Crear", size_hint_y=None, height=40)
        btn_ok.bind(on_release=self.confirmar_nombre_grupo)

        layout.add_widget(self.nombre_grupo_input)
        layout.add_widget(btn_ok)

        self.popup_nombre = Popup(
            title="Crear grupo",
            content=layout,
            size_hint=(0.7, 0.35)
        )

        self.popup_nombre.open()


    def confirmar_nombre_grupo(self, *_):
        nombre = self.nombre_grupo_input.text.strip()
        if not nombre:
            return

        self.popup_nombre.dismiss()
        self.enviar_grupo_servidor(nombre)


    def enviar_grupo_servidor(self, nombre_grupo):
        app = MDApp.get_running_app()

        miembros = [app.nombre_usuario] + list(self.selected)

        ok = app.network_client.create_group(nombre_grupo, miembros)

        if ok:
            print("Grupo creado correctamente")
            app.network_client.request_groups()
            self.manager.current = "lista"
        else:
            print("ERROR al crear el grupo")




# ---------------- 
# Chat de grupo 
# ----------------
class ChatGrupoScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.historial = ""
        root = MDBoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        self.add_widget(root)
        header = MDBoxLayout(size_hint_y=None, height=dp(56), spacing=dp(8))
        header.add_widget(MDFlatButton(text="←", theme_text_color="Custom", text_color=[1,1,1,1],
        size_hint=(None,None), size=(dp(44), dp(44)), on_release=self.volver))
        self.header = MDLabel(text="Chat Grupo", font_style="H6", theme_text_color="Custom", text_color=[1,1,1,1])
        header.add_widget(self.header)
        root.add_widget(header)

        self.scroll = MDScrollView()
        self.chat_log = MDLabel(text=self.historial, halign="left", valign="top", size_hint_y=None, markup=True, theme_text_color="Custom", text_color=[0.9,0.9,0.9,1])
        self.chat_log.bind(texture_size=self._update_height)
        self.scroll.add_widget(self.chat_log)
        root.add_widget(self.scroll)

        box = MDBoxLayout(spacing=dp(8), size_hint_y=None, height=dp(64))
        self.msg_input = MDTextField(hint_text="Escribe un mensaje…", mode="rectangle", size_hint_x=0.72, font_size="16sp")
        box.add_widget(self.msg_input)
        box.add_widget(MDRaisedButton(text="Enviar", md_bg_color=[0.2,0.6,1,1], size_hint_x=0.28, font_size="16sp", on_release=self.enviar))
        root.add_widget(box)

    def _update_height(self, instance, _value):
        instance.height = instance.texture_size[1]
        instance.text_size = (instance.width, None)
        self.scroll.scroll_y = 0

    def on_enter(self):
        app = MDApp.get_running_app()
        self.group_name = getattr(app, "grupo_actual", "")
        self.header.text = f"Grupo: {self.group_name}"
        self.historial = f"Conectado al {self.group_name}\n\n"
        self.chat_log.text = self.historial
        app.network_client.group_message_callback = self.on_group_message

    def on_group_message(self, group_name, sender, message):
        # Mostrar solo si es para este grupo
        if group_name == getattr(MDApp.get_running_app(), "grupo_actual", ""):
            Clock.schedule_once(lambda dt: self._append(sender, message))

    def _append(self, sender, msg):
        app = MDApp.get_running_app()
        if sender == app.nombre_usuario:
            self.historial += f"[color=8888ff]Tú:[/color] {msg}\n"
        else:
            self.historial += f"[color=88ff88]{sender}:[/color] {msg}\n"
        self.chat_log.text = self.historial

    def enviar(self, _):
        app = MDApp.get_running_app()
        txt = self.msg_input.text.strip()
        if txt and getattr(app, "grupo_actual", ""):
            if app.network_client.send_group_message(app.grupo_actual, txt):
                self.historial += f"[color=8888ff]Tú:[/color] {txt}\n"
            else:
                self.historial += "[color=ff4444]Error al enviar[/color]\n"
            self.chat_log.text = self.historial
            self.msg_input.text = ""

    def volver(self, _):
        self.manager.current = "lista"


# ---------------------------------------------------
# Pantalla: Chat
# ---------------------------------------------------
class ChatScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.historial = ""

        root = MDBoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        self.add_widget(root)

        header = MDBoxLayout(size_hint_y=None, height=dp(56), spacing=dp(8))
        header.add_widget(MDFlatButton(
            text="←",
            theme_text_color="Custom",
            text_color=[1, 1, 1, 1],
            size_hint=(None, None),
            size=(dp(44), dp(44)),
            font_size="18sp",
            on_release=self.volver,
        ))
        self.header = MDLabel(
            text="Chat",
            font_style="H6",
            theme_text_color="Custom",
            text_color=[1, 1, 1, 1],
        )
        header.add_widget(self.header)
        root.add_widget(header)

        self.scroll = MDScrollView()
        self.chat_log = MDLabel(
            text=self.historial,
            halign="left",
            valign="top",
            size_hint_y=None,
            markup=True,
            theme_text_color="Custom",
            text_color=[0.9, 0.9, 0.9, 1],
            font_size="16sp",
        )
        self.chat_log.bind(texture_size=self._update_height)
        self.scroll.add_widget(self.chat_log)
        root.add_widget(self.scroll)

        box = MDBoxLayout(spacing=dp(8), size_hint_y=None, height=dp(64))
        self.msg_input = MDTextField(
            hint_text="Escribe un mensaje…",
            mode="rectangle",
            size_hint_x=0.72,
            font_size="16sp",
        )
        box.add_widget(self.msg_input)
        box.add_widget(MDRaisedButton(
            text="Enviar",
            md_bg_color=[0.2, 0.6, 1, 1],
            size_hint_x=0.28,
            font_size="16sp",
            on_release=self.enviar,
        ))
        root.add_widget(box)

    def _update_height(self, instance, _value):
        instance.height = instance.texture_size[1]
        instance.text_size = (instance.width, None)
        self.scroll.scroll_y = 0

    def on_enter(self):
        app = MDApp.get_running_app()
        self.header.text = f"Chat con {app.usuario_destino}"
        self.historial = f"Conectado con {app.usuario_destino}\n\n"
        self.chat_log.text = self.historial
        app.network_client.message_callback = self.on_message_received

    def on_message_received(self, sender, message):
        Clock.schedule_once(lambda dt: self._append(sender, message))

    def _append(self, sender, msg):
        app = MDApp.get_running_app()
        if sender == app.usuario_destino:
            self.historial += f"[color=88ff88]{sender}:[/color] {msg}\n"
        else:
            self.historial += f"[color=ff8888]{sender}:[/color] {msg}\n"
        self.chat_log.text = self.historial

    def enviar(self, _):
        app = MDApp.get_running_app()
        txt = self.msg_input.text.strip()
        if txt and app.usuario_destino:
            if app.network_client.send_message(app.usuario_destino, txt):
                self.historial += f"[color=8888ff]Tú:[/color] {txt}\n"
            else:
                self.historial += "[color=ff4444]Error al enviar[/color]\n"
            self.chat_log.text = self.historial
            self.msg_input.text = ""

    def volver(self, _):
        self.manager.current = "lista"


# App

class YaviChatApp(MDApp):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.network_client = NetworkClient()

    def build(self):
        self.theme_cls.theme_style = "Dark"
        self.theme_cls.primary_palette = "Blue"

        self.title = "YaviChat LAN"
        self.nombre_usuario = ""
        self.carrera_usuario = ""
        self.usuario_destino = ""

        sm = ScreenManager()
        sm.add_widget(InicioScreen(name="inicio"))
        sm.add_widget(ListaUsuariosScreen(name="lista"))
        sm.add_widget(ChatScreen(name="chat"))
        sm.add_widget(CreateGroupScreen(name="crear_grupo"))
        sm.add_widget(ChatGrupoScreen(name="chat_grupo"))

        return sm

    def on_stop(self):
        self.network_client.disconnect()


if __name__ == "__main__":
    YaviChatApp().run()
