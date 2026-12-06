from cuentas_manager import cargar_cuentas, guardar_cuentas
import os
import asyncio
import re
from datetime import datetime
from dotenv import load_dotenv
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes, ConversationHandler
import requests

LARAVEL_API_URL = "https://fstflix.com/api/bot/credenciales"
LARAVEL_AUTH_URL = "https://fstflix.com/api/bot/verificar-acceso"
BOT_API_TOKEN = os.getenv("BOT_API_TOKEN", "fstflix_super_secret_bot_token_2026")

def check_telegram_access(telegram_id: int, email: str, plataforma: str, accion: str = None, telegram_user: str = None):
    try:
        response = requests.post(
            LARAVEL_AUTH_URL,
            json={
                "telegram_id": str(telegram_id),
                "telegram_user": str(telegram_user or ""),
                "correo": email,
                "plataforma": plataforma,
                "accion": accion or ""
            },
            headers={"Authorization": f"Bearer {BOT_API_TOKEN}"},
            timeout=10
        )
        if response.status_code == 200:
            return response.json()
        elif response.status_code in [400, 403, 404]:
            return response.json()
    except Exception as e:
        print(f"Error verificando acceso en Laravel: {e}")
    return {"success": False, "message": "No se pudo conectar con el servidor para validar tus accesos."}

def fetch_laravel_credentials(email: str):
    try:
        response = requests.post(
            LARAVEL_API_URL, 
            params={"correo": email},
            json={"correo": email},
            headers={"Authorization": f"Bearer {BOT_API_TOKEN}"},
            timeout=10
        )
        if response.status_code == 200:
            return response.json()
    except Exception as e:
        print(f"Error llamando a Laravel API: {e}")
    return None

from playwright.async_api import async_playwright

load_dotenv()
TOKEN = os.getenv("TELEGRAM_TOKEN", "TU_TOKEN_AQUI")
WEB_USER = os.getenv("WEB_USER", "Gianpierre")
WEB_PASS = os.getenv("WEB_PASS", "gianpier21")
ROYPLAY_CODE = "GIANPI4869"

CHOOSING_PLATFORM, CHOOSING_ACTION, TYPING_EMAIL = range(3)

ADMIN_ID = int(os.getenv("TELEGRAM_ADMIN_ID", "5190513736"))

def is_admin(user_id: int) -> bool:
    return user_id == ADMIN_ID

def is_allowed(user_id: int) -> bool:
    if is_admin(user_id):
        return True
    try:
        with open("usuarios_permitidos.txt", "r") as f:
            allowed = [int(line.strip()) for line in f if line.strip().isdigit()]
        if user_id in allowed:
            return True
    except FileNotFoundError:
        pass
    # Si no está en el txt local, consultar en la base de datos de Laravel si el Telegram ID existe
    try:
        res = requests.post(
            LARAVEL_AUTH_URL,
            json={"telegram_id": str(user_id)},
            headers={"Authorization": f"Bearer {BOT_API_TOKEN}"},
            timeout=5
        )
        if res.status_code in [200, 403]:
            data = res.json()
            # Si el endpoint reconoció el ID de Telegram (aunque no haya enviado correo aún), permitimos /start
            if data.get("cliente") or "no tienes ninguna" in data.get("message", "").lower():
                return True
    except Exception as e:
        print(f"Error consultando is_allowed en Laravel: {e}")
    return False



async def quitar_usuario(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_user.id != 5190513736:
        await update.message.reply_text("⛔ No tienes permisos.")
        return
        
    if not context.args:
        await update.message.reply_text("⚠️ Uso correcto: /quitar <ID_DE_TELEGRAM>")
        return
        
    quitar_id = context.args[0]
    
    if quitar_id == "5190513736":
        await update.message.reply_text("⚠️ No puedes eliminar tu propio ID de administrador.")
        return
        
    try:
        with open("usuarios_permitidos.txt", "r") as f:
            existentes = [line.strip() for line in f if line.strip().isdigit()]
            
        if quitar_id not in existentes:
            await update.message.reply_text("⚠️ Ese ID no está en la lista blanca.")
            return
            
        existentes.remove(quitar_id)
        
        with open("usuarios_permitidos.txt", "w") as f:
            for uid in existentes:
                f.write(f"{uid}\n")
                
        await update.message.reply_text(f"✅ El ID {quitar_id} fue eliminado. Ya no tiene acceso al bot.")
    except Exception as e:
        await update.message.reply_text(f"❌ Error al quitar el ID: {e}")

async def lista_usuarios(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_user.id != 5190513736:
        await update.message.reply_text("⛔ No tienes permisos.")
        return
        
    try:
        with open("usuarios_permitidos.txt", "r") as f:
            existentes = [line.strip() for line in f if line.strip().isdigit()]
            
        msg = "📋 *Usuarios Autorizados:*\n\n"
        for i, uid in enumerate(existentes, 1):
            admin_tag = " (Admin)" if uid == "5190513736" else ""
            msg += f"{i}. `{uid}`{admin_tag}\n"
            
        await update.message.reply_text(msg, parse_mode='Markdown')
    except Exception as e:
        await update.message.reply_text(f"❌ Error al leer la lista: {e}")


async def ver_historial(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_user.id != 5190513736:
        await update.message.reply_text("⛔ No tienes permisos.")
        return

    try:
        import os
        if not os.path.exists("historial_uso.txt"):
            await update.message.reply_text("📭 Aún no hay registros de uso.")
            return

        with open("historial_uso.txt", "r", encoding="utf-8") as f:
            lineas = f.readlines()

        if not lineas:
            await update.message.reply_text("📭 El historial está vacío.")
            return

        # Tomar las últimas 15 peticiones para no saturar el mensaje
        ultimas = lineas[-15:]
        msg = "📖 *Últimas 15 peticiones (Más recientes al final):*\n\n"
        
        # Usamos un bloque de código para que quede perfectamente alineado y limpio
        msg += "```text\n"
        for linea in ultimas:
            msg += f"{linea.strip()}\n"
        msg += "```"

        await update.message.reply_text(msg, parse_mode='Markdown')
    except Exception as e:
        await update.message.reply_text(f"❌ Error al leer el historial: {e}")

async def stats_uso(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_user.id != 5190513736:
        await update.message.reply_text("⛔ No tienes permisos.")
        return
        
    try:
        from datetime import datetime
        hoy = datetime.now().strftime("%Y-%m-%d")
        total_peticiones = 0
        peticiones_hoy = 0
        
        plataformas = {'netflix': 0, 'disney': 0, 'prime': 0}
        
        if os.path.exists("historial_uso.txt"):
            with open("historial_uso.txt", "r", encoding="utf-8") as f:
                lineas = f.readlines()
                total_peticiones = len(lineas)
                for linea in lineas:
                    if hoy in linea:
                        peticiones_hoy += 1
                    
                    if "netflix" in linea.lower(): plataformas['netflix'] += 1
                    elif "disney" in linea.lower(): plataformas['disney'] += 1
                    elif "prime" in linea.lower(): plataformas['prime'] += 1
                        
        msg = f"📊 *Estadísticas del Bot*\n\n"
        msg += f"📅 Peticiones hoy: *{peticiones_hoy}*\n"
        msg += f"📈 Total peticiones (Histórico): *{total_peticiones}*\n\n"
        msg += f"*Por plataforma (Histórico):*\n"
        msg += f"🔴 Netflix: {plataformas['netflix']}\n"
        msg += f"🔵 Disney: {plataformas['disney']}\n"
        msg += f"📦 Prime: {plataformas['prime']}\n"
        
        await update.message.reply_text(msg, parse_mode='Markdown')
    except Exception as e:
        await update.message.reply_text(f"❌ Error al leer las estadísticas: {e}")

async def agregar_usuario(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    # Solo tú (el admin principal)
    if update.effective_user.id != 5190513736:
        await update.message.reply_text("⛔ No tienes permisos de administrador para usar este comando.")
        return
        
    if not context.args:
        await update.message.reply_text("⚠️ Uso correcto: /agregar <ID_DE_TELEGRAM>")
        return
        
    nuevo_id = context.args[0]
    
    if not nuevo_id.isdigit():
        await update.message.reply_text("⚠️ El ID debe ser un número.")
        return
        
    # Verificar si ya existe
    try:
        with open("usuarios_permitidos.txt", "r") as f:
            existentes = [line.strip() for line in f if line.strip().isdigit()]
        if nuevo_id in existentes:
            await update.message.reply_text("⚠️ Ese ID ya está en la lista blanca.")
            return
    except:
        pass
        
    # Agregar
    try:
        with open("usuarios_permitidos.txt", "a") as f:
            f.write(f"\n{nuevo_id}\n")
        await update.message.reply_text(f"✅ ¡Éxito! El ID {nuevo_id} fue agregado a la lista blanca. Esa persona ya puede usar el bot de inmediato.")
    except Exception as e:
        await update.message.reply_text(f"❌ Error al guardar el ID: {e}")

async def mi_id(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(f"Tu ID de Telegram es: {update.effective_user.id}")

def check_15_mins(texto: str) -> tuple[bool, str]:
    meses = {'enero':1, 'febrero':2, 'marzo':3, 'abril':4, 'mayo':5, 'junio':6, 'julio':7, 'agosto':8, 'septiembre':9, 'octubre':10, 'noviembre':11, 'diciembre':12}
    match = re.search(r'(\d{1,2})\s+de\s+([a-z]+)\s+de\s+(\d{4}),\s+(\d{1,2}):(\d{2})', texto.lower())
    if not match:
        return True, "" 
        
    dia = int(match.group(1))
    mes_str = match.group(2)
    anio = int(match.group(3))
    hora = int(match.group(4))
    minuto = int(match.group(5))
    mes = meses.get(mes_str, 1)
    
    try:
        from datetime import timezone, timedelta
        codigo_time = datetime(anio, mes, dia, hora, minuto)
        now_utc = datetime.now(timezone.utc)
        now = now_utc.astimezone(timezone(timedelta(hours=-5))).replace(tzinfo=None)
        diff = now - codigo_time
        if diff.total_seconds() < 0:
            diff = codigo_time - now
            
        if diff.total_seconds() > 15 * 60:
            return False, "❌ El último código enviado ya venció. Por favor, solicita uno nuevo en la plataforma."
        return True, ""
    except:
        return True, ""

def is_valid_email(text: str) -> bool:
    if not text or len(text) > 254:
        return False
    pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
    return bool(re.match(pattern, text.strip()))

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.clear()
    if not is_allowed(update.effective_user.id):
        msg = "⛔ No tienes autorización para usar este bot."
        if update.message:
            await update.message.reply_text(msg)
        else:
            await update.callback_query.edit_message_text(msg)
        return ConversationHandler.END
        
    keyboard = [
        [InlineKeyboardButton("Netflix", callback_data="plat_netflix")],
        [InlineKeyboardButton("Disney", callback_data="plat_disney")],
    ]
    if is_admin(update.effective_user.id):
        keyboard.append([InlineKeyboardButton("Prime", callback_data="plat_prime")])
    keyboard.append([InlineKeyboardButton("Max (HBO)", callback_data="plat_max")])

    reply_markup = InlineKeyboardMarkup(keyboard)
    if update.message:
        await update.message.reply_text("¡Hola! Selecciona la plataforma que deseas ver:", reply_markup=reply_markup)
    else:
        await update.callback_query.edit_message_text("Selecciona la plataforma que deseas ver:", reply_markup=reply_markup)
    return CHOOSING_PLATFORM

async def platform_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    plataforma = query.data.split('_')[1]

    if plataforma == 'prime' and not is_admin(update.effective_user.id):
        await query.answer("⛔ Prime Video solo está disponible para el administrador.", show_alert=True)
        return CHOOSING_PLATFORM

    context.user_data['plataforma'] = plataforma

    if plataforma == 'netflix':

        keyboard = []
        # Disponible para todos los usuarios autorizados
        keyboard.append([InlineKeyboardButton("Código de inicio de sesión", callback_data="act_login")])
            
        keyboard.extend([
            [InlineKeyboardButton("Estoy de viaje", callback_data="act_travel")],
            [InlineKeyboardButton("Código de 6 dígitos", callback_data="act_6digits")],
            [InlineKeyboardButton("🔙 Volver", callback_data="back_to_start")]
        ])
        await query.edit_message_text(
            text=f"Has seleccionado Netflix. Ahora, elige el tipo de código:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return CHOOSING_ACTION
    else:
        # Disney y Prime van directo a pedir correo
        context.user_data['accion'] = 'unique'
        keyboard = [[InlineKeyboardButton("🔙 Volver", callback_data="back_to_start")]]
        await query.edit_message_text(
            text=f"Has seleccionado {plataforma.capitalize()}.\n\nPor favor, envíame el correo de la cuenta:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return TYPING_EMAIL

async def action_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    if query.data == "back_to_start":
        return await start(update, context)
        
    accion = query.data.split('_')[1]
    
    if accion == 'home':
        await query.answer("⛔ La opción de actualizar hogar se encuentra deshabilitada.", show_alert=True)
        return CHOOSING_ACTION
        
    context.user_data['accion'] = accion
    
    nombres = {'login': 'Código de inicio de sesión', 'travel': 'Estoy de viaje', 'home': 'Actualizar hogar', 'unique': 'Código único', '6digits': 'Código de 6 dígitos'}
    nombre = nombres.get(accion, accion)
    plat = context.user_data.get('plataforma').capitalize()
    
    await query.edit_message_text(text=f"Vas a solicitar: {nombre} para {plat}.\n\nPor favor, envíame el correo de la cuenta:")
    return TYPING_EMAIL

async def get_code_sdnetpanel(email: str, accion: str, panel_user_param: str = None, panel_pass_param: str = None) -> str:
    from playwright.async_api import async_playwright
    import os
    import re
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
        page = await browser.new_page()
        try:
            # Login dinámico o por defecto
            panel_user = panel_user_param if (panel_user_param and str(panel_user_param).strip()) else "Gianpierrre@gmail.com"
            panel_pass = panel_pass_param if (panel_pass_param and str(panel_pass_param).strip()) else "Gianpierrre"
            
            # Cuentas que usan el segundo panel
            cuentas_panel_2 = ["stephaney_kv19021997@hotmail.com"]
            if not panel_user_param and email.lower() in cuentas_panel_2:
                panel_user = "Gianpierrre02@gmail.com"
                
            await page.goto("https://sdnetpanel.com/login", timeout=30000)
            await page.wait_for_selector("input[type='email'], input[type='text']")
            inputs = page.locator("input")
            await inputs.nth(0).fill(panel_user)
            await inputs.nth(1).fill(panel_pass)
            await page.locator("button:has-text('Login'), button:has-text('Ingresar'), button:has-text('Iniciar sesión'), button[type='submit']").first.click()
            
            # Seleccionar Netflix
            await page.wait_for_selector("text='Netflix'", timeout=20000)
            await page.locator("text='Netflix'").first.click()
            
            # Mapeo de accion (soporta nombres del bot y de la web)
            accion_low = accion.lower()
            if accion_low in ['login', 'login_4']:
                opcion_text = 'Códigos de inicio de sesión'
            elif accion_low in ['travel', 'hogar_code']:
                opcion_text = 'Tu código de acceso temporal'
            elif accion_low in ['home', 'hogar_update']:
                opcion_text = 'Actualizar Hogar'
            elif accion_low in ['6digits', 'login_6']:
                opcion_text = 'Codigo de Verificacion de Inicio de seccion'
            else:
                opcion_text = 'Códigos de inicio de sesión'
                
            await page.wait_for_selector(f"text='{opcion_text}'", timeout=10000)
            await page.locator(f"text='{opcion_text}'").first.click()
            
            # Modal de busqueda
            await page.wait_for_selector("input", timeout=10000)
            
            # Llenar el correo visible
            inputs = page.locator("input")
            count = await inputs.count()
            for i in range(count):
                if await inputs.nth(i).is_visible():
                    await inputs.nth(i).fill(email)
                    break
                    
            # Click Buscar
            await page.locator("button:has-text('Buscar')").click()
            
            # === OPTIMIZACION: POLLING INTELIGENTE ===
            import time
            start_time = time.time()
            found_result = None
            
            is_link_action = accion_low in ['travel', 'hogar_code', 'home', 'hogar_update']
            
            while time.time() - start_time < 60: # Esperar máximo 60 segundos
                await page.wait_for_timeout(2000)
                
                modal = page.locator(".modal-content, div[role='dialog']").first
                if await modal.is_visible():
                    texto = await modal.inner_text()
                else:
                    texto = await page.locator("body").inner_text()

                texto_lower = (texto or "").lower()

                # Detectar si el correo corresponde a viaje o actualizar hogar
                is_travel_or_home = (
                    is_link_action 
                    or 'obtener código' in texto_lower 
                    or 'obtener codigo' in texto_lower
                    or 'acceso temporal' in texto_lower
                    or 'actualizar hogar' in texto_lower
                    or 'código de acceso' in texto_lower
                    or 'codigo de acceso' in texto_lower
                )

                # --- 1. EXTRACCIÓN DE ENLACES PRIORITARIA (VIAJE / ACTUALIZAR HOGAR) ---
                if is_travel_or_home:
                    link_extraido = None
                    
                    # Buscar evaluando en el DOM del modal y de todos los frames/iframes
                    for frame in page.frames:
                        try:
                            res = await frame.evaluate("""() => {
                                const isNetflixTravelOrHome = (href) => {
                                    if (!href) return false;
                                    const h = href.toLowerCase();
                                    // DEBE ser de netflix.com
                                    if (!h.includes('netflix.com')) return false;
                                    // PROHIBIDO paneles o dashboards
                                    if (h.includes('sdnetpanel') || h.includes('codeflix') || h.includes('dashboard')) return false;
                                    const ignoreList = ['help.netflix.com', 'termsofuse', 'privacy', '/browse', 'netflix.com/es/', 'netflix.com/en/'];
                                    if (ignoreList.some(ign => h.includes(ign))) return false;
                                    return true;
                                };

                                // 1. Buscar directamente enlaces <a> con texto de 'Obtener código' o 'Actualizar hogar'
                                const allLinks = Array.from(document.querySelectorAll('a'));
                                for (const a of allLinks) {
                                    const txt = (a.innerText || a.textContent || '').trim().toLowerCase();
                                    if (txt.includes('obtener c\u00f3digo') || txt.includes('obtener codigo') || txt.includes('obtener el c\u00f3digo') || txt.includes('obtener el codigo') || txt.includes('get code')) {
                                        if (isNetflixTravelOrHome(a.href)) return { href: a.href, tipo: 'travel' };
                                    }
                                    if (txt.includes('actualizar hogar') || txt.includes('s\u00ed, la envi\u00e9 yo') || txt.includes('si, la envie yo') || txt.includes('confirmar actualizaci\u00f3n')) {
                                        if (isNetflixTravelOrHome(a.href)) return { href: a.href, tipo: 'home' };
                                    }
                                }

                                // 2. Buscar en botones, contenedores o spans con el texto del botón que envuelvan un enlace de Netflix
                                const allElements = Array.from(document.querySelectorAll('button, [role="button"], span, div, td, b, strong, p'));
                                for (const el of allElements) {
                                    const txt = (el.innerText || el.textContent || '').trim().toLowerCase();
                                    if (txt === 'obtener c\u00f3digo' || txt === 'obtener codigo' || txt === 'obtener el c\u00f3digo' || txt === 'obtener el codigo' || txt.includes('obtener c\u00f3digo') || txt.includes('obtener codigo')) {
                                        const parentA = el.closest('a');
                                        if (parentA && isNetflixTravelOrHome(parentA.href)) return { href: parentA.href, tipo: 'travel' };
                                        const childA = el.querySelector('a');
                                        if (childA && isNetflixTravelOrHome(childA.href)) return { href: childA.href, tipo: 'travel' };
                                        if (el.tagName === 'A' && isNetflixTravelOrHome(el.href)) return { href: el.href, tipo: 'travel' };
                                    }
                                    if (txt.includes('actualizar hogar') || txt.includes('s\u00ed, la envi\u00e9 yo') || txt.includes('si, la envie yo')) {
                                        const parentA = el.closest('a');
                                        if (parentA && isNetflixTravelOrHome(parentA.href)) return { href: parentA.href, tipo: 'home' };
                                        const childA = el.querySelector('a');
                                        if (childA && isNetflixTravelOrHome(childA.href)) return { href: childA.href, tipo: 'home' };
                                        if (el.tagName === 'A' && isNetflixTravelOrHome(el.href)) return { href: el.href, tipo: 'home' };
                                    }
                                }

                                // 3. Buscar enlaces de Netflix con tokens específicos
                                for (const a of allLinks) {
                                    const href = a.href || '';
                                    if (isNetflixTravelOrHome(href)) {
                                        if (href.includes('travel') || href.includes('verify')) {
                                            return { href: href, tipo: 'travel' };
                                        }
                                        if (href.includes('update-primary-location')) {
                                            return { href: href, tipo: 'home' };
                                        }
                                        if (href.includes('nftoken')) {
                                            return { href: href, tipo: 'token' };
                                        }
                                    }
                                }
                                return null;
                            }""")
                            if res and res.get('href'):
                                link_extraido = res
                                break
                        except Exception:
                            pass

                    # Fallback general de enlaces: EXCLUSIVAMENTE para netflix.com
                    if not link_extraido:
                        hrefs = []
                        for frame in page.frames:
                            try:
                                f_hrefs = await frame.evaluate("() => Array.from(document.querySelectorAll('a')).map(a => a.href)")
                                if f_hrefs: hrefs.extend(f_hrefs)
                            except:
                                pass
                        try:
                            html_content = await page.content()
                            for frame in page.frames:
                                try: html_content += "\n" + await frame.content()
                                except: pass
                            import re as regex_mod
                            netflix_matches = regex_mod.findall(r'https?://[^\s"\'<>]*netflix\.com[^\s"\'<>]*', html_content)
                            hrefs.extend(netflix_matches)
                        except:
                            pass

                        ignore_list = ['help.netflix.com', 'termsofuse', 'privacy', '/browse', 'netflix.com/es/', 'netflix.com/en/', 'sdnetpanel', 'codeflix', 'dashboard']
                        for h in hrefs:
                            h_low = h.lower()
                            if 'netflix.com' in h_low and ('travel' in h_low or 'update-primary-location' in h_low or 'nftoken' in h_low or 'verify' in h_low):
                                if not any(ign in h_low for ign in ignore_list):
                                    tipo = 'travel' if ('travel' in h_low or 'nftoken' in h_low or 'verify' in h_low) else 'home'
                                    link_extraido = {'href': h, 'tipo': tipo}
                                    break

                        if not link_extraido:
                            for h in hrefs:
                                h_low = h.lower()
                                if 'netflix.com' in h_low and not any(ign in h_low for ign in ignore_list):
                                    link_extraido = {'href': h, 'tipo': 'travel' if is_link_action else 'general'}
                                    break

                    if link_extraido and link_extraido.get('href'):
                        url_final = link_extraido['href'].strip()
                        url_low = url_final.lower()
                        # Doble filtro estricto de seguridad: NUNCA enviar enlaces que no sean de netflix.com ni enlaces de paneles
                        if 'netflix.com' not in url_low or any(p in url_low for p in ['sdnetpanel', 'codeflix', 'dashboard', 'localhost', 'fstflix']):
                            link_extraido = None
                            continue

                        tipo_link = link_extraido.get('tipo', 'travel')
                        if accion_low in ['travel', 'hogar_code'] or tipo_link == 'travel':
                            found_result = f"🔗 Aquí tienes el enlace de Netflix para tu código de viaje:\n\n{url_final}"
                        else:
                            found_result = f"🏠 Aquí tienes el enlace de Netflix:\n\n{url_final}"
                        break

                    # En solicitudes de viaje/hogar, NO extraer números del correo, continuar polling
                    continue

                # --- 2. EXTRACCIÓN DE CÓDIGOS (LOGIN O 6 DÍGITOS) ---
                import re

                # Buscar código de 6 dígitos
                matches_6 = re.findall(r'\b\d\s*\d\s*\d\s*\d\s*\d\s*\d\b', texto)
                if matches_6 and (accion_low in ['6digits', 'login_6'] or not accion_low):
                    codigo = matches_6[0].replace(" ", "")
                    found_result = f"🔑 Aquí tienes el código extraído:\n\n`{codigo}`"
                    break

                # Buscar código de 4 dígitos exclusivamente para login de 4 dígitos
                if accion_low in ['login', 'login_4']:
                    # Primero intentar coincidencia contextual (ej: Código de inicio de sesión: 1234)
                    ctx_match = re.search(r'(?:c[oó]digo(?:\s+de\s+inicio\s+de\s+sesi[oó]n)?[:\s]+)(\d{4})\b', texto, re.IGNORECASE)
                    if ctx_match:
                        codigo = ctx_match.group(1)
                        found_result = f"🔑 Aquí tienes el código de inicio de sesión:\n\n`{codigo}`"
                        break

                    matches_4 = re.findall(r'\b\d\s*\d\s*\d\s*\d\b', texto)
                    anios = ("2020", "2021", "2022", "2023", "2024", "2025", "2026", "2027", "2028", "2029", "2030")
                    matches_4_clean = [m.replace(" ", "") for m in matches_4 if m.replace(" ", "") not in anios]
                    if matches_4_clean:
                        found_result = f"🔑 Aquí tienes el código de inicio de sesión:\n\n`{matches_4_clean[0]}`"
                        break

                elif matches_6:
                    codigo = matches_6[0].replace(" ", "")
                    found_result = f"🔑 Aquí tienes el código extraído:\n\n`{codigo}`"
                    break

            if found_result:
                return found_result
            # Fallback a captura SOLO si el texto/enlace no se pudo extraer
            path = os.path.join(os.getcwd(), "resultado_sdnetpanel.png")
            if await modal.is_visible():
                await modal.screenshot(path=path)
            else:
                await page.screenshot(path=path)
            return "❌ No se encontró ningún código. Tiempo de espera agotado o cuenta sin mensajes."
            
        except Exception as e:
            print(f"Error SDNetPanel: {e}", flush=True)
            return f"❌ Hubo un error al consultar el código. {str(e)}"
        finally:
            await browser.close()

async def get_code_codeflix(email: str, accion: str, panel_user_param: str = None, panel_pass_param: str = None) -> str:
    from playwright.async_api import async_playwright
    import os
    import re
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
        page = await browser.new_page()
        try:
            await page.goto("https://codeflix.cc")
            await page.locator("text='Iniciar sesión'").first.click()
            await page.wait_for_selector("input[type='text']", timeout=5000)
            
            p_user = panel_user_param if panel_user_param else WEB_USER
            p_pass = panel_pass_param if panel_pass_param else WEB_PASS
            await page.locator("input[type='text']").fill(p_user)
            await page.locator("input[type='password']").fill(p_pass)
            await page.locator("text='Iniciar sesión'").last.click()
            
            # Esperar a que la página cargue completamente (usamos Buscar código como referencia de que el DOM está listo)
            await page.wait_for_selector("text='Buscar código'", timeout=15000)
            await page.wait_for_timeout(2000) # Dar un respiro a JS para inicializar los tabs
            
            # Clicar en Bandeja
            await page.locator("text='Bandeja'").first.click()
            
            # Buscar el input visible específicamente (por si hay inputs ocultos de otras pestañas)
            await page.wait_for_selector("input[placeholder='Filtrar por email o asunto...']", state="visible", timeout=10000)
            await page.locator("input[placeholder='Filtrar por email o asunto...']").fill(email)
            await page.wait_for_timeout(2000) # Dar tiempo a que filtre
            
            # Polling inteligente en Bandeja
            import time
            start_time = time.time()
            
            while time.time() - start_time < 45:
                await page.wait_for_timeout(2000)
                
                # Extraemos todo el texto
                texto_bandeja = await page.locator("body").inner_text()
                
                # Validamos si los resultados cargaron buscando el email
                blocks = texto_bandeja.lower().split(email.lower())
                if len(blocks) < 2:
                    continue # Aún no carga o no hay resultados
                
                # Iteramos por TODOS los correos cargados para este email
                correo_valido_encontrado = False
                texto_correo_valido = ""
                hubo_correo_antiguo = False
                minutos_antiguo = None
                
                for i in range(1, len(blocks)):
                    tag_part = blocks[i-1][-80:]
                    body_part = blocks[i][:400]
                    email_text = tag_part + email.lower() + body_part
                    
                    # Validar que el tipo de mensaje coincida con la accion solicitada
                    accion_low = accion.lower()
                    if accion_low in ['login', 'login_4']:
                        # Si tiene etiquetas opuestas claras (como viaje o hogar), omitir
                        if any(opuesto in tag_part for opuesto in ['viaje', 'hogar']):
                            continue
                    elif accion_low in ['6digits', 'login_6'] and 'otro' not in tag_part and '6' not in tag_part:
                        continue
                    elif accion_low in ['travel', 'hogar_code'] and 'viaje' not in tag_part:
                        continue
                    elif accion_low in ['home', 'hogar_update'] and 'hogar' not in tag_part:
                        continue
                    
                    # Verificamos si es reciente
                    tiempos_min = re.findall(r'hace\s+(\d+)\s+min', email_text)
                    es_reciente = False
                    import re as rx
                    if tiempos_min:
                        minutos = int(tiempos_min[0])
                        if minutos <= 15:
                            es_reciente = True
                        else:
                            hubo_correo_antiguo = True
                            if minutos_antiguo is None or minutos < minutos_antiguo:
                                minutos_antiguo = minutos
                    elif "justo ahora" in email_text or "segundos" in email_text:
                        es_reciente = True
                    elif "hace 1 min" in email_text or "hace 2 min" in email_text:
                        es_reciente = True
                    elif rx.search(r'hace\s+\d+s', email_text):
                        es_reciente = True
                    
                    if not es_reciente:
                        continue
                        
                    # Si llegamos aquí, encontramos un correo que cumple todo (tipo correcto y es reciente)
                    correo_valido_encontrado = True
                    texto_correo_valido = email_text
                    break # Salimos del for, ya encontramos el correo correcto
                
                if not correo_valido_encontrado:
                    # Esperamos en el loop while por si llega uno nuevo
                    continue
                
                # Dependiendo de la accion extraemos del correo válido que encontramos
                accion_norm = accion.lower()
                if accion_norm in ['6digits', 'login_6']:
                    matches = re.findall(r'\b(\d{6})\b', texto_correo_valido)
                    if matches:
                        return f"🔑 Aquí tienes el código de 6 dígitos:\n\n`{matches[0]}`"
                elif accion_norm in ['login', 'login_4']:
                    matches = re.findall(r'\b(\d{4})\b', texto_correo_valido)
                    matches = [m for m in matches if m not in ("2023", "2024", "2025", "2026", "2027", "2028")]
                    if matches:
                        return f"🔑 Aquí tienes el código de inicio de sesión:\n\n`{matches[0]}`"
                elif accion_norm in ('travel', 'home', 'hogar_code', 'hogar_update'):
                    # También extraemos todos los enlaces
                    hrefs = []
                    try:
                        for frame in page.frames:
                            frame_hrefs = await frame.evaluate("() => Array.from(document.querySelectorAll('a')).map(a => a.href)")
                            if frame_hrefs: hrefs.extend(frame_hrefs)
                    except:
                        pass
                    try:
                        html_content = await page.content()
                        for frame in page.frames:
                            try: html_content += await frame.content()
                            except: pass
                        import re as regex_mod
                        regex_urls = regex_mod.findall(r'https?://[^\s"\'<>]+', html_content)
                        hrefs.extend(regex_urls)
                    except:
                        pass

                    # Buscar el enlace de Netflix
                    ignore_list = ['help.netflix.com', 'termsofuse', 'privacy', '/browse', 'netflix.com/es/', 'netflix.com/en/', 'codeflix', 'sdnetpanel', 'dashboard']
                    prefix_link = "🔗 Aquí tienes el enlace de Netflix para tu código de viaje:\n\n" if accion_norm in ('travel', 'hogar_code') else "🏠 Aquí tienes el enlace:\n\n"
                    for href in hrefs:
                        h_low = href.lower()
                        if 'netflix.com' in h_low and not any(ign in h_low for ign in ignore_list):
                            return f"{prefix_link}{href}"
                    
                    # Enlace específico de viaje/hogar
                    for href in hrefs:
                        h_low = href.lower()
                        if 'netflix.com' in h_low and ('update-primary-location' in h_low or 'travel' in h_low or 'nftoken' in h_low or 'verify' in h_low):
                            if not any(ign in h_low for ign in ignore_list):
                                return f"{prefix_link}{href}"
                else:
                    # Si no coincide con ninguna acción específica, intentar extraer cualquier código
                    matches = re.findall(r'\b(\d{4,6})\b', texto_correo_valido)
                    matches = [m for m in matches if m not in ("2023", "2024", "2025", "2026", "2027", "2028")]
                    if matches:
                        return f"🔑 Aquí tienes el código extraído:\n\n`{matches[0]}`"
                            
            if hubo_correo_antiguo:
                tiempo_str = f"hace {minutos_antiguo} min" if minutos_antiguo else "hace más de 15 minutos"
                return f"❌ El último código registrado llegó {tiempo_str} y ya no es válido (máximo 15 min). Por favor, solicita reenviar el código en tu pantalla o televisor y vuelve a consultar."

            return "❌ No se encontró ningún código reciente en la bandeja de entrada. Por favor, solicita reenviar el código en la pantalla y vuelve a intentarlo en unos segundos."
            
        except Exception as e:
            print(f"Error CodeFlix: {e}", flush=True)
            return f"❌ Hubo un error de conexión al consultar el código. {str(e)}"
        finally:
            await browser.close()

async def get_code_max_botcodesall(email: str) -> str:
    """Consulta códigos de Max / HBO directamente al bot @CODESALL_BOT mediante Telethon."""
    from telethon import TelegramClient
    import time

    api_id = int(os.getenv("TELEGRAM_API_ID", 33736577))
    api_hash = os.getenv("TELEGRAM_API_HASH", "44b2c837add09429129c81f9910d68ef")
    session_file = os.path.join(os.path.dirname(__file__), "telethon_session")

    if not os.path.exists(f"{session_file}.session"):
        return "❌ El servicio de códigos para Max no está configurado temporalmente."

    client = TelegramClient(session_file, api_id, api_hash)
    try:
        await client.connect()
        if not await client.is_user_authorized():
            return "❌ El servicio de códigos para Max no está disponible temporalmente."

        target_bot = "@CODESALL_BOT"
        # Enviar comando al bot mayorista
        sent_msg = await client.send_message(target_bot, f"/hbocode {email}")
        sent_id = sent_msg.id
        
        # Esperar respuesta del bot (hasta 30 segundos)
        start_time = time.time()
        while time.time() - start_time < 30:
            await asyncio.sleep(2)
            messages = await client.get_messages(target_bot, limit=3)
            for msg in messages:
                # Comprobar que sea un mensaje posterior al que nosotros enviamos
                if msg.id > sent_id and not msg.out:
                    texto = (msg.text or "").strip()
                    
                    # 1. Si es el mensaje temporal de barra de progreso [■□□□□□□□□□] o carga, ignorar y seguir esperando
                    if any(c in texto for c in ['■', '□', '░', '▒', '▓', '⏳', 'Buscando', 'Cargando', 'consultando']):
                        continue
                    if texto.startswith('[') and texto.endswith(']') and len(texto) < 25:
                        continue
                    
                    # 2. Si el bot devolvió el código
                    match = re.search(r'C[oó]digo:\s*`?([0-9]{4,8})`?', texto, re.IGNORECASE)
                    if match:
                        return f"🔑 Aquí tienes el código de Max:\n\n`{match.group(1)}`"
                    
                    # 3. Si el bot devolvió error o aviso
                    if any(err_kw in texto.lower() for err_kw in [
                        "sin resultados", "no se encontr", "sin c", "no registrado", "no pertenece", "venci", "expir"
                    ]) or texto.startswith("❌"):
                        # Limpiar barras de progreso tipo [■■■■■■■■■■] o `[■■■■■■■■■■]` 100%, asteriscos, guiones bajos
                        msg_limpio = re.sub(r'[`\[][■\/\s#\-—]+[`\]]', '', texto)
                        msg_limpio = re.sub(r'\d+%', '', msg_limpio)
                        msg_limpio = re.sub(r'\*\*HBO\*\*\s*—?', '', msg_limpio, flags=re.IGNORECASE)
                        msg_limpio = msg_limpio.replace('*', '').replace('_', '').replace('`', '').replace('❌', '').replace('—', '').strip()
                        return f"❌ {msg_limpio}"
                    
                    # 4. Cualquier otro texto del bot que tenga un código de 6 dígitos
                    match_dig = re.search(r'\b([0-9]{6})\b', texto)
                    if match_dig:
                        return f"🔑 Aquí tienes el código de Max:\n\n`{match_dig.group(1)}`"
                    
                    return f"ℹ️ Respuesta:\n\n{texto}"

        return "❌ Tiempo de espera agotado. No se recibió respuesta en los últimos 30 segundos."
    except Exception as e:
        print(f"Error consultando @CODESALL_BOT con Telethon: {e}", flush=True)
        return f"❌ Hubo un error de conexión al consultar el código: {str(e)}"
    finally:
        await client.disconnect()

async def get_code_wsp(email: str, plataforma: str = "netflix") -> str:
    """Consulta códigos a través del microservicio de WhatsApp."""
    try:
        url = "http://127.0.0.1:3001/api/wsp/get-code"
        resp = await asyncio.to_thread(
            lambda: requests.post(url, json={"email": email, "plataforma": plataforma}, timeout=60)
        )
        if resp.status_code == 200:
            data = resp.json()
            if data.get("success") and data.get("codigo"):
                codigo = str(data.get("codigo", "")).strip()
                tipo = data.get("tipo", "codigo")
                if tipo == "link" or codigo.startswith("http://") or codigo.startswith("https://"):
                    return f"🔗 Aquí tienes el enlace de confirmación:\n\n{codigo}"
                else:
                    plat_nombre = "Disney+" if "dis" in str(plataforma).lower() else "Netflix"
                    return f"🔑 Aquí tienes el código de {plat_nombre}:\n\n`{codigo}`"
            elif not data.get("success") and data.get("error"):
                raw_err = str(data.get("error", "")).strip()
                # Safety net: verificar si contiene un link o código válido adentro
                match_url = re.search(r'https?://[^\s<>"`]+', raw_err)
                if match_url:
                    return f"🔗 Aquí tienes el enlace de confirmación:\n\n{match_url.group(0)}"
                match_pin = re.search(r'(?:C[ÓO]DIGO|PIN|CLAVE)\s*[:=-]?\s*[`*\'"\s]*([0-9]{4,8})', raw_err, re.IGNORECASE)
                if match_pin:
                    return f"🔑 Aquí tienes el código de Netflix:\n\n`{match_pin.group(1)}`"
                return f"❌ {raw_err}"
            else:
                return f"ℹ️ Respuesta:\n\n{data.get('raw', 'Sin código')}"
        elif resp.status_code == 503:
            return "❌ El servicio de WhatsApp no está conectado actualmente en el servidor."
        else:
            try:
                err_data = resp.json()
                return f"❌ {err_data.get('error', 'Error en el servicio de WhatsApp')}"
            except:
                return f"❌ Error de comunicación con WhatsApp (HTTP {resp.status_code})"
    except requests.exceptions.Timeout:
        return "❌ Tiempo de espera agotado (60s). No se recibió respuesta a tiempo."
    except Exception as e:
        print(f"Error llamando al microservicio WSP: {e}", flush=True)
        return f"❌ No se pudo conectar con el microservicio de WhatsApp: {e}"

async def get_code_royplay(email: str, plataforma: str) -> str:
    plat_map = {
        'disney': 'disney',
        'prime': 'amazon_code',
        'amazon': 'amazon_code',
        'amazon_code': 'amazon_code',
        'max': 'hbo_max',
        'hbo': 'hbo_max',
        'hbo_max': 'hbo_max',
        'crunchyroll': 'crunchyroll',
        'paramount': 'paramount',
        'spotify': 'spotify_code',
        'spotify_code': 'spotify_code',
        'vix': 'vix_code',
        'vix_code': 'vix_code',
    }
    target_plat = plat_map.get(plataforma.lower(), 'disney')

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
        # Forzar zona horaria de Perú para que el renderizado web y el check coincidan visualmente
        context = await browser.new_context(timezone_id="America/Lima")
        page = await context.new_page()

        captured_json = {}
        async def on_response(response):
            if "reseller.royplay.com" in response.url and response.request.method == "POST":
                try:
                    data = await response.json()
                    captured_json.update(data)
                except Exception:
                    pass
        page.on("response", on_response)

        try:
            await page.goto("https://reseller.royplay.com", wait_until="domcontentloaded", timeout=45000)

            # Esperamos que cargue el título para asegurarnos de que la página renderizó
            await page.wait_for_selector("text='Gestión de Códigos'", timeout=15000)

            # Llenar inputs de acceso y correo (evitando el checkbox de recordarCódigo)
            if await page.locator("#codigo_acceso").count() > 0:
                await page.fill("#codigo_acceso", ROYPLAY_CODE)
                await page.fill("#correo", email)
            else:
                text_inputs = page.locator("input:not([type='hidden']):not([type='checkbox'])")
                if await text_inputs.count() >= 2:
                    await text_inputs.nth(0).fill(ROYPLAY_CODE)
                    await text_inputs.nth(1).fill(email)
                else:
                    return "❌ No se encontraron los campos visibles en el sistema."

            # Seleccionar plataforma usando el nuevo menú interactivo
            await page.evaluate("""(target) => {
                const opt = document.querySelector(`.platform-option[data-value="${target}"]`);
                if (opt) {
                    opt.click();
                } else {
                    const sel = document.getElementById('tipo_codigo');
                    if (sel) {
                        sel.value = target;
                        sel.dispatchEvent(new Event('change'));
                    }
                }
            }""", target_plat)

            # Click en el botón de búsqueda
            await page.click("#searchBtn")

            # Esperar a que la búsqueda inicie y finalice (el botón searchBtn se deshabilita mientras busca)
            try:
                await page.wait_for_selector("#searchBtn[disabled]", timeout=5000)
            except Exception:
                pass

            try:
                await page.wait_for_selector("#searchBtn:not([disabled])", timeout=35000)
            except Exception:
                return "❌ El servicio tardó demasiado en responder (Timeout)."

            await page.wait_for_timeout(1000)

            # Verificar si el servidor devolvió un error (caja de error en pantalla)
            error_box = page.locator("#errorBox")
            if await error_box.is_visible():
                err_text_elem = page.locator("#errorText")
                err_msg = (await err_text_elem.inner_text()).strip() if await err_text_elem.count() > 0 else (await error_box.inner_text()).strip()
                if "15 min" in err_msg.lower() or "no se encontraron" in err_msg.lower():
                    return "❌ No se encontraron códigos recientes para este correo en la base de datos (últimos 15 min)."
                elif err_msg:
                    return f"❌ {err_msg}"

            # Verificar si el JSON capturado reporta error
            if captured_json.get("error"):
                err_msg = captured_json["error"].strip()
                if "15 min" in err_msg.lower() or "no se encontraron" in err_msg.lower():
                    return "❌ No se encontraron códigos recientes para este correo en la base de datos (últimos 15 min)."
                elif err_msg:
                    return f"❌ {err_msg}"

            # 1. Intentar extraer el código directamente de .caja-codigo (nueva interfaz)
            caja_codigo = page.locator(".caja-codigo").first
            if await caja_codigo.count() > 0 and await caja_codigo.is_visible():
                codigo = await caja_codigo.get_attribute("data-codigo")
                if not codigo:
                    codigo = (await caja_codigo.inner_text()).strip()
                    m = re.search(r'\b(\d{4,8})\b', codigo)
                    if m:
                        codigo = m.group(1)
                if codigo:
                    return f"🔑 Aquí tienes el código extraído:\n\n`{codigo.strip()}`"

            # 2. Intentar extraer enlace de restablecimiento / acceso (.btn-enlace)
            btn_enlace = page.locator(".btn-enlace").first
            if await btn_enlace.count() > 0 and await btn_enlace.is_visible():
                enlace = await btn_enlace.get_attribute("href")
                if enlace:
                    return f"🔗 Aquí tienes el enlace de acceso / restablecimiento:\n\n{enlace}"

            # 3. Fallback: buscar código en el cuerpo del correo capturado vía AJAX
            emails = captured_json.get("emails", [])
            if emails and isinstance(emails, list) and len(emails) > 0:
                primer_email = emails[0]
                body_html = primer_email.get("body", "")
                m = re.search(r'\b(\d{6})\b', body_html)
                if m:
                    return f"🔑 Aquí tienes el código extraído:\n\n`{m.group(1)}`"
                m_any = re.search(r'\b(\d{4,8})\b', body_html)
                if m_any:
                    return f"🔑 Aquí tienes el código extraído:\n\n`{m_any.group(1)}`"

            # 4. Fallback final: Si no se encontró texto, capturar pantalla para depuración
            path = os.path.join(os.getcwd(), "resultado_royplay.png")
            await page.screenshot(path=path)
            return "❌ No se encontraron códigos recientes para este correo en la base de datos."

        except Exception as e:
            try:
                title = await page.title()
                cur_url = page.url
            except Exception:
                title, cur_url = "?", "?"
            print(f"Error royplay (url={cur_url}, title={title}): {e}", flush=True)
            return f"Hubo un error de conexión con el sistema. Detalle para depuración:\n\n{str(e)}"
        finally:
            await browser.close()



async def get_code_cpanel_imap(email_cuenta: str, password: str, servidor: str) -> str:
    try:
        return await asyncio.wait_for(asyncio.to_thread(_get_code_cpanel_imap_sync, email_cuenta, password, servidor), timeout=25.0)
    except Exception as e:
        return f"❌ Hubo un error de red o timeout al leer {email_cuenta}." 

def _get_code_cpanel_imap_sync(email_cuenta: str, password: str, servidor: str) -> str:
    import imaplib
    import email
    import re
    from datetime import datetime, timezone, timedelta

    try:
        # Intentar conectar al servidor IMAP de cPanel
        mail = imaplib.IMAP4_SSL(servidor, timeout=15)
        mail.login(email_cuenta, password)
        mail.select("inbox")
        
        status, messages = mail.search(None, '(OR (FROM "disney") (SUBJECT "Disney"))')
        if status != "OK":
            status, messages = mail.search(None, '(FROM "disney")')
        if status != "OK" or not messages[0]:
            return f"❌ No se encontraron códigos recientes para {email_cuenta}."
            
        email_ids = messages[0].split()
        for e_id in reversed(email_ids[-10:]):
            res, msg_data = mail.fetch(e_id, "(RFC822)")
            for response_part in msg_data:
                if isinstance(response_part, tuple):
                    msg = email.message_from_bytes(response_part[1])
                    
                    date_tuple = email.utils.parsedate_tz(msg.get('Date'))
                    if date_tuple:
                        local_date = datetime.fromtimestamp(email.utils.mktime_tz(date_tuple), timezone.utc)
                        now = datetime.now(timezone.utc)
                        diff = now - local_date
                        if diff > timedelta(minutes=15):
                            continue
                    
                    body = ""
                    if msg.is_multipart():
                        for part in msg.walk():
                            if part.get_content_type() == "text/html":
                                try:
                                    body = part.get_payload(decode=True).decode('utf-8', 'ignore')
                                    break
                                except:
                                    pass
                    else:
                        try:
                            body = msg.get_payload(decode=True).decode('utf-8', 'ignore')
                        except:
                            pass
                            
                    if not body and msg.is_multipart():
                        for part in msg.walk():
                            if part.get_content_type() == "text/plain":
                                try:
                                    body = part.get_payload(decode=True).decode('utf-8', 'ignore')
                                    break
                                except:
                                    pass
                    if not body:
                        continue
                        
                    import html as html_lib
                    texto_limpio = re.sub(r'<style.*?>.*?</style>', ' ', html_lib.unescape(body), flags=re.DOTALL | re.IGNORECASE)
                    texto_limpio = re.sub(r'[\u200b-\u200f\u202a-\u202e\ufeff\xad]', '', texto_limpio)
                    texto_limpio = re.sub(r'</?(?:span|b|strong|font|i|u|em)\b[^>]*>', '', texto_limpio, flags=re.IGNORECASE)
                    texto_limpio = re.sub(r'<[^>]+>', ' ', texto_limpio)
                    matches = re.findall(r'(?<!#)\b(\d{6})\b', texto_limpio)
                    codigos_reales = [m for m in matches if m not in ('707070', '000000', 'ffffff')]
                    
                    if codigos_reales:
                        mail.logout()
                        return f"🔑 Aquí tienes el código extraído:\n\n`{codigos_reales[0]}`"

        mail.logout()
        return f"❌ Se encontraron correos para {email_cuenta}, pero ninguno en los últimos 15 min."
        
    except Exception as e:
        print(f"Error IMAP Cpanel para {email_cuenta}: {e}", flush=True)
        return f"❌ Hubo un error de conexión al buzón de {email_cuenta}."


import asyncio
async def get_code_gmail(email_cuenta: str, app_password: str) -> str:
    try:
        return await asyncio.wait_for(asyncio.to_thread(_get_code_gmail_sync, email_cuenta, app_password), timeout=25.0)
    except Exception as e:
        return f"❌ Hubo un error de red o timeout al leer {email_cuenta}." 

def _get_code_gmail_sync(email_cuenta: str, app_password: str) -> str:
    import imaplib
    import email
    from email.header import decode_header
    import re
    from datetime import datetime, timezone, timedelta

    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com", 993, timeout=15)
        mail.login(email_cuenta, app_password.replace(" ", ""))
        from email.header import decode_header as _dec_hdr
        def _decode_hdr(val):
            if not val:
                return ""
            out = []
            for part, enc in _dec_hdr(val):
                if isinstance(part, bytes):
                    out.append(part.decode(enc or 'utf-8', 'ignore'))
                else:
                    out.append(str(part))
            return "".join(out)

        months_en = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
        since_dt = datetime.now(timezone.utc) - timedelta(days=1)
        since_str = f"{since_dt.day:02d}-{months_en[since_dt.month - 1]}-{since_dt.year}"

        folders_to_check = ["INBOX", '"[Gmail]/Spam"', '"[Gmail]/All Mail"', '"[Gmail]/Todos"']
        found_any_disney = False

        for folder in folders_to_check:
            try:
                sel_status, _ = mail.select(folder, readonly=True)
                if sel_status != "OK":
                    continue
            except Exception:
                continue

            status, messages = mail.search(None, f'SINCE {since_str}')
            if status != "OK" or not messages[0]:
                continue

            email_ids = messages[0].split()
            print(f"[GMAIL {email_cuenta}] {folder}: {len(email_ids)} correos desde {since_str}", flush=True)

            for e_id in reversed(email_ids[-25:]):
                res, hdr_data = mail.fetch(e_id, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])")
                raw_hdr = None
                for part in hdr_data:
                    if isinstance(part, tuple):
                        raw_hdr = part[1]
                        break
                if not raw_hdr:
                    continue
                hdr_msg = email.message_from_bytes(raw_hdr)
                subj = _decode_hdr(hdr_msg.get('Subject', ''))
                from_hdr = _decode_hdr(hdr_msg.get('From', ''))

                if 'disney' not in subj.lower() and 'disney' not in from_hdr.lower():
                    continue

                found_any_disney = True
                date_tuple = email.utils.parsedate_tz(hdr_msg.get('Date'))
                diff_min = None
                if date_tuple:
                    local_date = datetime.fromtimestamp(email.utils.mktime_tz(date_tuple), timezone.utc)
                    now = datetime.now(timezone.utc)
                    diff = now - local_date
                    diff_min = round(diff.total_seconds() / 60, 1)
                    if diff > timedelta(minutes=15):
                        print(f"[GMAIL {email_cuenta}] Saltando correo antiguo ({diff_min} min): {subj[:50]}", flush=True)
                        continue

                res, msg_data = mail.fetch(e_id, "(RFC822)")
                for response_part in msg_data:
                    if not isinstance(response_part, tuple):
                        continue
                    msg = email.message_from_bytes(response_part[1])
                    html_parts = []
                    text_parts = []
                    if msg.is_multipart():
                        for part in msg.walk():
                            ctype = part.get_content_type()
                            if ctype == "text/html":
                                payload = part.get_payload(decode=True)
                                if payload:
                                    html_parts.append(payload.decode('utf-8', 'ignore'))
                            elif ctype == "text/plain":
                                payload = part.get_payload(decode=True)
                                if payload:
                                    text_parts.append(payload.decode('utf-8', 'ignore'))
                    else:
                        payload = msg.get_payload(decode=True)
                        if payload:
                            html_parts.append(payload.decode('utf-8', 'ignore'))

                    import html as html_lib
                    codigos_reales = []
                    for raw in html_parts + text_parts:
                        texto_limpio = re.sub(r'<style.*?>.*?</style>', ' ', html_lib.unescape(raw), flags=re.DOTALL | re.IGNORECASE)
                        texto_limpio = re.sub(r'[\u200b-\u200f\u202a-\u202e\ufeff\xad]', '', texto_limpio)
                        texto_limpio = texto_limpio.replace('\xa0', ' ')
                        texto_limpio = re.sub(r'</?(?:span|b|strong|font|i|u|em)\b[^>]*>', '', texto_limpio, flags=re.IGNORECASE)
                        texto_limpio = re.sub(r'<[^>]+>', ' ', texto_limpio)
                        matches = re.findall(r'(?<!#)\b(\d{6})\b', texto_limpio)
                        codigos_reales = [m for m in matches if m not in ('707070', '000000', 'ffffff')]
                        if not codigos_reales:
                            spaced = re.findall(r'(?<!\d)(\d(?:\s+\d){5})(?!\d)', texto_limpio)
                            for s in spaced:
                                c = re.sub(r'\s+', '', s)
                                if c not in ('707070', '000000', 'ffffff'):
                                    codigos_reales.append(c)
                        if codigos_reales:
                            break

                    print(f"[GMAIL {email_cuenta}] Correo reciente ({diff_min} min) subj='{subj[:50]}' codigos={codigos_reales}", flush=True)
                    if codigos_reales:
                        mail.logout()
                        return f"🔑 Aquí tienes el código extraído de {email_cuenta}:\n\n`{codigos_reales[0]}`"

        mail.logout()
        if not found_any_disney:
            return f"❌ No se encontraron correos recientes de Disney en {email_cuenta}."
        return "❌ Se encontraron correos de Disney, pero ninguno reciente con un código válido (15 min)."

    except Exception as e:
        print(f"Error IMAP Gmail para {email_cuenta}: {e}", flush=True)
        return f"❌ Hubo un error de conexión al leer {email_cuenta}."

async def get_code_mttmail(email_cliente: str, user: str = None, password: str = None, url: str = None) -> str:
    from playwright.async_api import async_playwright
    import re
    
    panel_user = user or "fstflix"
    panel_pass = password or "@juarez21"
    panel_url = url or "https://mttmail.net/"
    
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
            page = await browser.new_page()
            
            await page.goto(panel_url, wait_until="domcontentloaded", timeout=25000)

            # Iniciar sesión si lo pide
            if await page.locator("#usuario").count() > 0:
                await page.locator("#usuario").fill(panel_user)
                await page.locator("#password").fill(panel_pass)
                await page.locator(".login-submit").click()
                await page.wait_for_timeout(3000)

            # Esperar a que cargue el buscador
            await page.wait_for_selector("#correo", timeout=20000)
            
            # Buscar el correo
            await page.locator("#correo").fill(email_cliente)
            await page.locator(".mail-query-button").click()
            
            # Esperar a que carguen los resultados o el estado de "vacío"
            await page.wait_for_selector(".mail-workspace", timeout=10000)
            
            # Si dice que está vacío
            if await page.locator(".mail-list-empty").is_visible():
                await browser.close()
                return "❌ No hay mensajes recientes (en los últimos 15 minutos) para esta cuenta."
                
            # Intentar extraer el código directo del atributo de copiado que tiene el panel
            botones_codigo = await page.locator("[data-mail-copy-code]").count()
            if botones_codigo > 0:
                codigo = await page.locator("[data-mail-copy-code]").first.get_attribute("data-mail-copy-code")
                if codigo:
                    await browser.close()
                    return f"🔑 Aquí tienes el código extraído:\n\n`{codigo.strip()}`"
                    
            # Plan B: Si no hay botón, entrar al primer mensaje y usar nuestra lógica de regex
            links = await page.locator("[data-mail-message-link]").count()
            if links > 0:
                await page.locator("[data-mail-message-link]").first.click()
                await page.wait_for_selector(".mail-reader-panel", timeout=5000)
                
                # Darle 1 segundo al contenido para renderizarse
                await page.wait_for_timeout(1000)
                cuerpo = await page.locator(".mail-reader-panel").inner_html()
                
                texto_limpio = re.sub(r'<style.*?>.*?</style>', ' ', cuerpo, flags=re.DOTALL | re.IGNORECASE)
                texto_limpio = re.sub(r'<[^>]+>', ' ', texto_limpio)
                
                matches = re.findall(r'(?<!#)\b(\d{6})\b', texto_limpio)
                codigos_reales = [m for m in matches if m not in ('707070', '000000', 'ffffff')]
                
                await browser.close()
                if codigos_reales:
                    return f"🔑 Aquí tienes el código extraído:\n\n`{codigos_reales[0]}`"
            
            await browser.close()
            return "❌ Se encontraron mensajes, pero no se pudo extraer el código PIN."
    except Exception as e:
        try:
            cur_url = page.url
            title = await page.title()
        except Exception:
            cur_url, title = panel_url, "?"
        print(f"Error MTTMail Playwright (url={cur_url}, title={title}, user={panel_user}): {e}", flush=True)
        return "❌ Hubo un error de conexión al buscar en el panel secundario."

async def receive_email(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    raw_text = (update.message.text or "").strip()

    # Si el usuario quiere reiniciar o cancelar
    if raw_text.lower() in ['/start', 'start']:
        return await start(update, context)

    if raw_text.lower() in ['cancelar', 'cancel', 'salir', 'volver', 'inicio', 'menu', '/cancel', '/cancelar']:
        context.user_data.clear()
        await update.message.reply_text("Operación cancelada. Escribe /start para comenzar de nuevo.")
        return ConversationHandler.END

    if not is_valid_email(raw_text):
        await update.message.reply_text(
            "⚠️ *Correo no válido*\n\n"
            "El formato ingresado no corresponde a un correo electrónico.\n"
            "Por favor, ingresa un correo electrónico correcto (ejemplo: `nombre@ejemplo.com`) o escribe /start para reiniciar:",
            parse_mode='Markdown'
        )
        return TYPING_EMAIL

    email = raw_text
    plataforma = context.user_data.get('plataforma')
    accion = context.user_data.get('accion')
    
    # Registro de uso
    try:
        with open("historial_uso.txt", "a", encoding="utf-8") as f:
            fecha = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            u = update.effective_user
            nombre = u.username or u.first_name or "Desconocido"
            f.write(f"[{fecha}] Usuario: @{nombre} (ID: {u.id}) | Plataforma: {plataforma} | Acción: {accion} | Correo: {email}\n")
    except:
        pass
        
    # 1. Validación de autorización de acceso en la Web por Telegram ID
    telegram_id = update.effective_user.id
    telegram_user = update.effective_user.username or update.effective_user.first_name or ""
    auth_check = check_telegram_access(telegram_id, email, plataforma, accion, telegram_user)
    if not auth_check.get("success"):
        error_msg = auth_check.get("message", "⛔ No tienes autorización para solicitar códigos de esta cuenta.")
        if auth_check.get("es_caida"):
            await update.message.reply_text(f"❌ {error_msg}")
        else:
            await update.message.reply_text(f"⛔ *Acceso Denegado*\n\n{error_msg}", parse_mode='Markdown')
        return ConversationHandler.END

    msg = await update.message.reply_text("Buscando tu respuesta en la plataforma, espera unos segundos... ⏳")
    
    email_low = email.lower()
    
    # Intentar obtener configuración dinámica de scraping desde Laravel
    laravel_data = fetch_laravel_credentials(email_low)
    resultado = None

    if laravel_data and laravel_data.get('success'):
        scraping = laravel_data.get('scraping', {})
        modo = scraping.get('modo')
        l_user = scraping.get('user')
        l_pass = scraping.get('pass')
        l_url = scraping.get('url')

        if modo in ['wsp_garu', 'bot_wsp']:
            resultado = await get_code_wsp(email_low, plataforma)
        elif modo == 'panel_sdnet':
            resultado = await get_code_sdnetpanel(email_low, accion, l_user, l_pass)
        elif modo == 'panel_codeflix':
            resultado = await get_code_codeflix(email, accion, l_user, l_pass)
        elif modo in ['panel_generico', 'panel_mttmail', 'mttmail']:
            if l_url and 'royplay' in str(l_url).lower():
                resultado = await get_code_royplay(email_low, plataforma)
            else:
                resultado = await get_code_mttmail(email_low, l_user, l_pass, l_url)
        elif modo == 'imap' and l_pass and ('gmail' in str(l_user).lower() or 'gmail' in email_low):
            base_gmail = email_low.split('+')[0] + '@gmail.com' if ('+' in email_low and email_low.endswith('@gmail.com')) else email_low
            resultado = await get_code_gmail(base_gmail, l_pass)
        elif modo == 'imap' and l_pass:
            l_server = l_url if l_url else f"mail.{email_low.split('@')[1]}"
            resultado = await get_code_cpanel_imap(email_low, l_pass, l_server)

    # Fallback si Laravel no tenía credenciales específicas
    if not resultado:
        cuentas_data = cargar_cuentas()
        gmail_passwords = cuentas_data.get("gmail_passwords", {})
        cpanel_accounts = cuentas_data.get("cpanel_accounts", {})
        sdnet_emails = cuentas_data.get("sdnet_emails", [])
        wsp_emails = cuentas_data.get("wsp_emails", [])

        base_email = email_low
        if '+' in email_low and email_low.endswith('@gmail.com'):
            base_email = email_low.split('+')[0] + '@gmail.com'

        if plataforma in ['max', 'hbo']:
            resultado = await get_code_max_botcodesall(email_low)
        elif plataforma == 'netflix':
            if email_low in wsp_emails:
                resultado = await get_code_wsp(email_low, plataforma)
            elif email_low in sdnet_emails:
                resultado = await get_code_sdnetpanel(email_low, accion)
            else:
                resultado = await get_code_codeflix(email, accion)
        elif plataforma == 'prime':
            resultado = await get_code_royplay(email, plataforma)
        elif plataforma == 'disney':
            if email_low in wsp_emails:
                resultado = await get_code_wsp(email_low, "disney")
            elif email_low in cpanel_accounts:
                acc = cpanel_accounts[email_low]
                resultado = await get_code_cpanel_imap(email_low, acc['pass'], acc['server'])
            elif base_email in gmail_passwords:
                resultado = await get_code_gmail(base_email, gmail_passwords[base_email])
        elif email_low.endswith('@mttplay.net') or email_low.endswith('@mttpe.com'):
            resultado = await get_code_mttmail(email_low)
        else:
            resultado = await get_code_royplay(email, plataforma)
    
    bad_domains = ['sdnetpanel', 'codeflix', 'royplay', 'mttmail', 'localhost', '127.0.0.1']
    if any(bd in resultado.lower() for bd in bad_domains):
        resultado = "❌ No se encontró ningún código o enlace reciente de Netflix. Por favor, solicita reenviar el código en tu pantalla o televisor y vuelve a intentar."

    if resultado.startswith("SCREENSHOT:"):
        path = resultado.split("SCREENSHOT:")[1]
        try:
            caption_text = "✅ No encontré el texto exacto, pero aquí tienes la captura:"
            await update.message.reply_photo(photo=open(path, 'rb'), caption=caption_text)
        except Exception:
            pass
        await msg.delete()
    else:
        if resultado.startswith(("❌", "⛔", "⚠️")):
            await update.message.reply_text(resultado)
        else:
            await update.message.reply_text(f"✅ ¡Respuesta obtenida!\n\n{resultado}")
        await msg.delete()

    # Registrar solicitud en Laravel para el historial del panel
    try:
        t_user = update.effective_user.username or update.effective_user.first_name or "Desconocido"
        requests.post(
            "https://fstflix.com/api/bot/registrar-solicitud",
            json={
                "telegram_id": str(update.effective_user.id),
                "telegram_user": str(t_user),
                "correo": email,
                "plataforma": plataforma,
                "accion": accion or "",
                "resultado": resultado
            },
            headers={"Authorization": f"Bearer {BOT_API_TOKEN}"},
            timeout=5
        )
    except Exception as ex:
        print(f"Error registrando solicitud en Laravel: {ex}", flush=True)
        
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.clear()
    await update.message.reply_text("Operación cancelada. Escribe /start para empezar.")
    return ConversationHandler.END



async def add_sdnet(update, context):
    if update.effective_user.id != 5190513736: return
    try:
        email = context.args[0].lower()
        data = cargar_cuentas()
        if email not in data["sdnet_emails"]:
            data["sdnet_emails"].append(email)
            guardar_cuentas(data)
            await update.message.reply_text(f"✅ {email} agregado a SDNetPanel.")
        else:
            await update.message.reply_text("⚠️ El correo ya existía en SDNetPanel.")
    except:
        await update.message.reply_text("📝 Uso correcto: /add_sdnet correo@ejemplo.com")


async def add_sdnet2(update, context):
    if update.effective_user.id != 5190513736: return
    try:
        email = context.args[0].lower()
        data = cargar_cuentas()
        
        # Guardarlo en la lista general para saber que es de SDNetPanel
        if email not in data["sdnet_emails"]:
            data["sdnet_emails"].append(email)
            
        # Y guardarlo en la lista específica del panel 2
        if "sdnet_emails_panel2" not in data:
            data["sdnet_emails_panel2"] = []
            
        if email not in data["sdnet_emails_panel2"]:
            data["sdnet_emails_panel2"].append(email)
            guardar_cuentas(data)
            await update.message.reply_text(f"✅ {email} agregado a SDNetPanel (Acceso Nuevo: Gianpierrre02).")
        else:
            await update.message.reply_text("⚠️ El correo ya existía en el panel nuevo.")
    except:
        await update.message.reply_text("📝 Uso correcto: /add_sdnet2 correo@ejemplo.com")

async def add_gmail(update, context):
    if update.effective_user.id != 5190513736: return
    try:
        email = context.args[0].lower()
        password = context.args[1]
        data = cargar_cuentas()
        data["gmail_passwords"][email] = password
        guardar_cuentas(data)
        await update.message.reply_text(f"✅ {email} agregado a Gmail IMAP.")
    except:
        await update.message.reply_text("📝 Uso correcto: /add_gmail correo@gmail.com pass_de_app")

async def add_cpanel(update, context):
    if update.effective_user.id != 5190513736: return
    try:
        email = context.args[0].lower()
        password = context.args[1]
        server = context.args[2]
        data = cargar_cuentas()
        data["cpanel_accounts"][email] = {"pass": password, "server": server}
        guardar_cuentas(data)
        await update.message.reply_text(f"✅ {email} agregado a cPanel IMAP.")
    except:
        await update.message.reply_text("📝 Uso correcto: /add_cpanel correo@dominio.com password servidor.com")

async def add_wsp(update, context):
    if update.effective_user.id != 5190513736: return
    try:
        email = context.args[0].lower()
        data = cargar_cuentas()
        if "wsp_emails" not in data:
            data["wsp_emails"] = []
        if email not in data["wsp_emails"]:
            data["wsp_emails"].append(email)
            guardar_cuentas(data)
            await update.message.reply_text(f"✅ {email} enrutado a Bot WhatsApp.")
        else:
            await update.message.reply_text("⚠️ El correo ya existía en la lista de WhatsApp.")
    except:
        await update.message.reply_text("📝 Uso correcto: /add_wsp correo@ejemplo.com")

async def comandos(update, context):
    if update.effective_user.id != 5190513736: return
    texto = """
🛠 <b>COMANDOS DE ADMINISTRADOR</b> 🛠

👥 Gestión de Usuarios:
/agregar [ID] - Autoriza a un usuario
/quitar [ID] - Revoca acceso
/lista - Muestra usuarios autorizados
/mi_id - Muestra el ID del usuario

📊 Estadísticas:
/stats - Uso total
/historial - Descargar historial TXT

⚙️ Gestión de Cuentas (Correos):
/add_wsp [correo] - Enruta a Bot WhatsApp
/add_sdnet [correo] - Enruta a SDNetPanel (Acceso 1)
/add_sdnet2 [correo] - Enruta a SDNetPanel (Acceso 2)
/add_gmail [correo] [pass_app] - Agrega Gmail (IMAP)
/add_cpanel [correo] [pass] [server] - Agrega cPanel (IMAP)

Nota: Los correos que no agregues con estos comandos irán por defecto a CodeFlix o según su proveedor en el sistema web.
"""
    await update.message.reply_text(texto)

import threading
import asyncio
from aiohttp import web

def run_web_server():
    async def background_scrape(data):
        try:
            email = data.get("email", "").lower()
            plataforma = data.get("plataforma", "").lower()
            accion = data.get("accion", "")
            job_id = data.get("job_id", "")
            
            laravel_data = fetch_laravel_credentials(email)
            if laravel_data and laravel_data.get('es_caida'):
                resultado = f"❌ {laravel_data.get('message', 'Hubo un problema con la cuenta, contacta a soporte.')}"
                callback_url = data.get("callback_url", "https://fstflix.com/api/bot/callback")
                try:
                    requests.post(callback_url, json={"job_id": job_id, "resultado": resultado}, headers={"Authorization": f"Bearer {BOT_API_TOKEN}"}, timeout=15)
                except Exception as ex:
                    print(f"[API Web] Error callback caida: {ex}")
                return

            resultado = "Error: no se encontró configuración en Laravel o fallo en las credenciales."
            
            if laravel_data and laravel_data.get('success'):
                scraping = laravel_data.get('scraping', {})
                modo = scraping.get('modo')
                l_user = scraping.get('user')
                l_pass = scraping.get('pass')
                l_url = scraping.get('url')
                
                if plataforma in ['max', 'hbo']:
                    resultado = await get_code_max_botcodesall(email)
                elif modo in ['wsp_garu', 'bot_wsp']:
                    resultado = await get_code_wsp(email, plataforma)
                elif modo == 'panel_sdnet':
                    resultado = await get_code_sdnetpanel(email, accion, l_user, l_pass)
                elif modo == 'panel_codeflix':
                    resultado = await get_code_codeflix(email, accion, l_user, l_pass)
                elif modo in ['panel_generico', 'panel_mttmail', 'mttmail']:
                    if l_url and 'royplay' in str(l_url).lower():
                        resultado = await get_code_royplay(email, plataforma)
                    else:
                        resultado = await get_code_mttmail(email, l_user, l_pass, l_url)
                elif modo == 'imap' and l_pass and ('gmail' in str(l_user).lower() or 'gmail' in email.lower()):
                    base_gmail = email.split('+')[0] + '@gmail.com' if ('+' in email and email.endswith('@gmail.com')) else email
                    resultado = await get_code_gmail(base_gmail, l_pass)
                elif modo == 'imap' and l_pass:
                    l_server = l_url if l_url else f"mail.{email.split('@')[1]}"
                    resultado = await get_code_cpanel_imap(email, l_pass, l_server)
                else:
                    # Fallback maestro con las credenciales locales de config_cuentas.json
                    cuentas_data = cargar_cuentas()
                    gmail_passwords = cuentas_data.get("gmail_passwords", {})
                    cpanel_accounts = cuentas_data.get("cpanel_accounts", {})
                    wsp_emails = cuentas_data.get("wsp_emails", [])
                    sdnet_emails = cuentas_data.get("sdnet_emails", [])
                    
                    base_email = email
                    if '+' in email and email.endswith('@gmail.com'):
                        base_email = email.split('+')[0] + '@gmail.com'

                    if email in wsp_emails:
                        resultado = await get_code_wsp(email, plataforma)
                    elif base_email in gmail_passwords:
                        resultado = await get_code_gmail(base_email, gmail_passwords[base_email])
                    elif email in cpanel_accounts:
                        acc = cpanel_accounts[email]
                        resultado = await get_code_cpanel_imap(email, acc['pass'], acc['server'])
                    elif email.endswith('@mttplay.net') or email.endswith('@mttpe.com'):
                        resultado = await get_code_mttmail(email)
                    elif plataforma == 'netflix':
                        if email in sdnet_emails:
                            resultado = await get_code_sdnetpanel(email, accion)
                        else:
                            resultado = await get_code_codeflix(email, accion)
                    else:
                        resultado = await get_code_royplay(email, plataforma)
            
            bad_domains = ['sdnetpanel', 'codeflix', 'royplay', 'mttmail', 'localhost', '127.0.0.1']
            if any(bd in resultado.lower() for bd in bad_domains):
                resultado = "❌ No se encontró ningún código o enlace reciente de Netflix. Por favor, solicita reenviar el código en tu pantalla o televisor y vuelve a intentar."

            # Enviar resultado de vuelta a Laravel
            callback_url = data.get("callback_url", "https://fstflix.com/api/bot/callback")
            try:
                requests.post(callback_url, json={"job_id": job_id, "resultado": resultado}, headers={"Authorization": f"Bearer {BOT_API_TOKEN}"}, timeout=15)
                print(f"[API Web] Resultado enviado a Laravel para job {job_id}")
            except Exception as ex:
                print(f"[API Web] Error enviando callback a Laravel: {ex}")

        except Exception as e:
            print(f"[API Web] Error en tarea de fondo: {e}")
            try:
                requests.post(data.get("callback_url"), json={"job_id": data.get("job_id"), "resultado": f"Error interno: {str(e)}"}, headers={"Authorization": f"Bearer {BOT_API_TOKEN}"}, timeout=10)
            except:
                pass

    async def handle_scrape(request):
        try:
            data = await request.json()
            email = (data.get("email") or "").strip()
            print(f"[API Web] Solicitud recibida: {email} | {data.get('plataforma')} | {data.get('accion')}")

            if not is_valid_email(email):
                return web.json_response({
                    "success": False,
                    "error": "El correo ingresado no tiene un formato válido."
                }, status=400)
            
            # Lanzar tarea en segundo plano sin bloquear la respuesta HTTP
            asyncio.create_task(background_scrape(data))
            
            return web.json_response({"success": True, "message": "Extracción iniciada en segundo plano..."})
        except Exception as e:
            print(f"[API Web] Error procesando la petición inicial: {e}")
            return web.json_response({"success": False, "error": str(e)}, status=500)

    async def init_app():
        app = web.Application()
        app.router.add_post('/api/scrape', handle_scrape)
        return app

    # Creamos un nuevo bucle de eventos para el hilo del servidor web
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    app = loop.run_until_complete(init_app())
    
    # Configuramos el servidor manualmente para evitar errores de hilos (set_wakeup_fd)
    runner = web.AppRunner(app)
    loop.run_until_complete(runner.setup())
    site = web.TCPSite(runner, '0.0.0.0', 8000)
    loop.run_until_complete(site.start())
    
    print("[API Web] Servidor web interno iniciado en puerto 8000...")
    
    try:
        loop.run_forever()
    finally:
        loop.run_until_complete(runner.cleanup())

async def zeyn_order_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.effective_message.text or ""
    low = text.lower()
    if ("nuevo pedido" in low or "pedido renovado" in low or "zeyn.digital" in low) and ("perfil" in low or "asiento:" in low or "wa.me" in low or "vencimiento" in low):
        status_msg = await update.message.reply_text("🔄 Procesando pedido de Zeyn...")
        try:
            res = requests.post(
                "https://fstflix.com/api/bot/procesar-pedido-zeyn",
                json={"mensaje": text, "origen": "telegram"},
                headers={"Authorization": f"Bearer {BOT_API_TOKEN}"},
                timeout=20
            )
            data = res.json()
            if res.status_code == 200 and data.get("success"):
                pin_info = f" (PIN: `{data.get('pin')}`)" if data.get('pin') else ""
                msg = (
                    f"✅ *¡Pedido Zeyn Registrado con Éxito!*\n\n"
                    f"📦 *Pedido:* `#{data.get('pedido_id', 'N/A')}`\n"
                    f"👤 *Distribuidor:* `{data.get('cliente')}`\n"
                    f"🔑 *PIN de acceso a códigos:* `{data.get('codigo_acceso')}`\n"
                    f"📧 *Cuenta:* `{data.get('correo')}`\n"
                    f"📺 *Perfil:* {data.get('perfil')}{pin_info}\n"
                    f"📅 *Vence:* {data.get('vence')}\n\n"
                    f"🌐 El distribuidor ya tiene acceso automático para pedir códigos en `/codigos` usando su PIN."
                )
                await status_msg.edit_text(msg, parse_mode="Markdown")
            else:
                err_msg = data.get("message", "Error desconocido procesando el pedido.")
                await status_msg.edit_text(f"❌ *No se pudo registrar el pedido:*\n{err_msg}", parse_mode="Markdown")
        except Exception as e:
            await status_msg.edit_text(f"❌ Error conectando con el servidor: {str(e)}")


def main():
    app = Application.builder().token(TOKEN).connect_timeout(30).read_timeout(30).write_timeout(30).pool_timeout(30).build()
    app.add_handler(MessageHandler(filters.TEXT & filters.Regex(r"(?i)(NUEVO\s+PEDIDO|PEDIDO\s+RENOVADO|zeyn\.digital)"), zeyn_order_handler))
    app.add_handler(CommandHandler("mi_id", mi_id))
    app.add_handler(CommandHandler("agregar", agregar_usuario))
    app.add_handler(CommandHandler("quitar", quitar_usuario))
    app.add_handler(CommandHandler("lista", lista_usuarios))
    app.add_handler(CommandHandler("stats", stats_uso))
    app.add_handler(CommandHandler("historial", ver_historial))
    app.add_handler(CommandHandler("add_wsp", add_wsp))
    app.add_handler(CommandHandler("add_sdnet", add_sdnet))
    app.add_handler(CommandHandler("add_sdnet2", add_sdnet2))
    app.add_handler(CommandHandler("add_gmail", add_gmail))
    app.add_handler(CommandHandler("add_cpanel", add_cpanel))
    app.add_handler(CommandHandler("comandos", comandos))
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            CHOOSING_PLATFORM: [CallbackQueryHandler(platform_handler, pattern="^plat_")],
            CHOOSING_ACTION: [CallbackQueryHandler(action_handler, pattern="^act_|^back_to_start$")],
            TYPING_EMAIL: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receive_email),
                CallbackQueryHandler(action_handler, pattern="^back_to_start$")
            ],
        },
        fallbacks=[
            CommandHandler("cancel", cancel),
            CommandHandler("cancelar", cancel),
            CommandHandler("start", start),
        ],
        allow_reentry=True,
        conversation_timeout=300.0,
    )
    app.add_handler(conv_handler)
    print("Bot con fix de inputs ocultos iniciado...", flush=True)
    threading.Thread(target=run_web_server, daemon=True).start()
    app.run_polling()

if __name__ == "__main__":
    main()
