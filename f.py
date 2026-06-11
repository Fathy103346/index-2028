import telebot
import json
import asyncio
import threading
import time
import random
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
from telethon import TelegramClient, functions, events
from telethon.sessions import StringSession
from telethon.errors import SessionPasswordNeededError, FloodWaitError
from datetime import datetime, timedelta

API_ID = 21430428 
API_HASH = '392e6e97020d4503856592c6ae5afddc' 

TOKEN = "8100797174:AAEOUAyV9Ec7L0FP0b1mzSj9ml0TzzNLEVc" 
bot = telebot.TeleBot(TOKEN)
ADMIN_ID = 5611940857

SESSIONS_FILE = "sessions.json"
AUTOPOST_SETTINGS_FILE = "autopost_settings.json"
VIP_USERS_FILE = "vip_users.json"
VIP_CODES_FILE = "vip_codes.json"
AUTOREPLY_SETTINGS_FILE = "autoreply_settings.json" 

FORCED_SUB_CHANNEL = "@H_0RSE" 

AUTOPOST_SETTINGS = {}
AUTOREPLY_SETTINGS = {} 
AUTOPOST_THREADS = {} 
AUTOREPLY_MONITORS = {} 
GROUP_CREATION_FLAGS = {} 
PRIVATE_BROADCAST_FLAGS = {} 

def load_json(file):
    try:
        with open(file, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}
    except Exception:
        return {}

def save_json(file, data):
    with open(file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

def load_sessions():
    data = load_json(SESSIONS_FILE)
    return data if isinstance(data, list) else []

def save_session(new_session, user_id):
    sessions = load_sessions()
    if not any(sess.get('session') == new_session for sess in sessions):
        sessions.append({"session": new_session, "user_id": user_id})
        save_json(SESSIONS_FILE, sessions)

def delete_session(session_to_delete, user_id):
    sessions = load_sessions()
    new_sessions = [s for s in sessions if not (s.get('session') == session_to_delete and s.get('user_id') == user_id)]
    save_json(SESSIONS_FILE, new_sessions)

def load_autopost_settings():
    global AUTOPOST_SETTINGS
    AUTOPOST_SETTINGS = load_json(AUTOPOST_SETTINGS_FILE)
    for chat_id in AUTOPOST_SETTINGS:
        settings = AUTOPOST_SETTINGS[chat_id]
        settings.setdefault("enabled", False)
        settings.setdefault("interval", 3600)
        settings.setdefault("mode", "random")
        settings.setdefault("specific_index", 0)
        settings.setdefault("phrases", ["منشور تلقائي افتراضي - قم بالتعديل في قائمة الكلايش"])
        settings.setdefault("target_groups", [])

def save_autopost_settings():
    save_json(AUTOPOST_SETTINGS_FILE, AUTOPOST_SETTINGS)

def load_autoreply_settings():
    global AUTOREPLY_SETTINGS
    AUTOREPLY_SETTINGS = load_json(AUTOREPLY_SETTINGS_FILE)
    for chat_id in AUTOREPLY_SETTINGS:
        settings = AUTOREPLY_SETTINGS[chat_id]
        settings.setdefault("enabled", False)
        settings.setdefault("welcome_messages", ["مرحباً بك في الحساب، اترك رسالتك وانتظر الرد."])

def save_autoreply_settings():
    save_json(AUTOREPLY_SETTINGS_FILE, AUTOREPLY_SETTINGS)

def load_vip_users():
    return load_json(VIP_USERS_FILE)

def save_vip_users(data):
    save_json(VIP_USERS_FILE, data)

def load_vip_codes():
    return load_json(VIP_CODES_FILE)

def save_vip_codes(data):
    save_json(VIP_CODES_FILE, data)

def is_vip(user_id):
    if user_id == ADMIN_ID:
        return True 

    vip_users = load_vip_users()
    user_id_str = str(user_id)
    
    if user_id_str in vip_users:
        expiry_date_str = vip_users[user_id_str]
        
        if expiry_date_str == "lifetime":
            return True
        
        if expiry_date_str == "not_vip_yet":
            return False
            
        if expiry_date_str == "expired":
            return False

        try:            
            expiry_date = datetime.strptime(expiry_date_str, "%Y-%m-%d %H:%M:%S")
            return datetime.now() < expiry_date
        except ValueError:
            return False
    return False

def get_vip_expiry_text(user_id):
    if user_id == ADMIN_ID:
        return "المطور (دائم)"
        
    vip_users = load_vip_users()
    user_id_str = str(user_id)
    
    if user_id_str in vip_users:
        expiry_date_str = vip_users[user_id_str]
        
        if expiry_date_str == "lifetime":
            return "دائم"
            
        if expiry_date_str == "not_vip_yet":
            return "لا يوجد"
            
        if is_vip(user_id):
            return datetime.strptime(expiry_date_str, "%Y-%m-%d %H:%M:%S").strftime("%Y-%m-%d %H:%M")
        else:
            return "منتهي"
    return "لا يوجد"

def check_forced_subscribe(user_id):
    try:
        member = bot.get_chat_member(FORCED_SUB_CHANNEL, user_id)
        if member.status in ['member', 'administrator', 'creator']:
            return True
        else:
            return False
            
    except Exception:
        return False

def forced_subscribe_markup():
    markup = InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton("✅ اضغط للاشتراك أولاً", url=f"https://t.me/{FORCED_SUB_CHANNEL.replace('@', '')}"))
    markup.add(InlineKeyboardButton("🔄 تحقق من الاشتراك بعد الإنضمام", callback_data="check_sub_and_continue"))
    return markup    

def main_menu(chat_id):
    load_autopost_settings()
    settings = AUTOPOST_SETTINGS.get(str(chat_id), {})
    status = settings.get("enabled", False)
    status_text = "✅ مُفعّل" if status else "❌ مُوقف"
    
    vip_status_text = f"👑 VIP: {get_vip_expiry_text(chat_id)}"
    
    markup = InlineKeyboardMarkup()
    
    markup.row(
        InlineKeyboardButton("‹ إدارة الحسابات ›", callback_data="account_menu"),
        InlineKeyboardButton("‹ إدارة المجموعات ›", callback_data="group_menu")
    )
    markup.row(
        InlineKeyboardButton("‹ إدارة الكلايش ›", callback_data="klaish_menu"),
        InlineKeyboardButton("‹ إعدادات النشر ⚙️ ›", callback_data="autopost_settings_menu")
    )

    markup.row(
        InlineKeyboardButton("▶️ تشغيل النشر", callback_data="start_autopost"),
        InlineKeyboardButton("❌ إيقاف النشر", callback_data="stop_autopost")
    )
    
    markup.add(InlineKeyboardButton(f"‹ {vip_status_text} ›", callback_data="vip_status")) 
    markup.add(InlineKeyboardButton(f"‹ حالة النشر: {status_text} ›", callback_data="current_status")) 
    markup.add(InlineKeyboardButton(f"‹ انشاء مجموعات ›", callback_data="create_groups"))

    if chat_id == ADMIN_ID:
        markup.add(InlineKeyboardButton("🛠️ لوحة تحكم المشرف", callback_data="admin_panel"))

    markup.row(
        InlineKeyboardButton("ᯓ 𓆩 ˹𝒑𝒓𝒐𝒈𝒓𝒂𝒎𝒎𝒆𝒓 𝒇𝒓𝒂𝒐𝒏˼ 𓆪 𓆃", url="https://t.me/f_r_3_a_o_n"),
    )
    return markup

def get_trial_menu(user_id):
    markup = InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton("استخدام كود تفعيل VIP", callback_data="use_vip_code")) 
    
    markup.add(InlineKeyboardButton("🎰 جرب حظك (اربح 10 دقائق)", callback_data="trial_select_roulette"))
    
    markup.row(
        InlineKeyboardButton("ᯓ 𓆩 ˹𝒑𝒓𝒐𝒈𝒓𝒂𝒎𝒎𝒆𝒓 𝒇𝒓𝒂𝒐𝒏˼ 𓆪 𓆃", url="https://t.me/f_r_3_a_o_n"),
    )
    return markup
    
@bot.callback_query_handler(func=lambda call: call.data.startswith("trial_select_"))
def process_trial_selection(call):
    user_id = str(call.from_user.id)
    selection = call.data.split("_")[-1]
    
    vip_users = load_vip_users()
    user_id_int = int(user_id)

    if is_vip(user_id_int):
        bot.answer_callback_query(call.id, "✅ أنت مشترك VIP بالفعل!", show_alert=True)
        send_welcome(call.message)
        return

    if user_id in vip_users and vip_users[user_id] != "not_vip_yet":
        bot.answer_callback_query(
            call.id, 
            "❌ لا يمكنك الحصول على فترة تجريبية لأنني أعطيتك واحدة سابقاً. للاشتراك راسل المطور @f_r_3_a_o_n", 
            show_alert=True
        )
        return
        
    new_expiry = datetime.now()
    duration_text = ""
        
    if selection == '15m':
        new_expiry += timedelta(minutes=15)
        duration_text = "15 دقيقة"
        message_text = "⌁︙ أهلاً بك بقسم الفترة التجريبية. تم منحك فترة تجريبية لمدة **15 دقيقة**.\nيمكنك الآن استخدام البوت."
            
    elif selection == 'random':
        random_durations = {
            "5 دقائق": timedelta(minutes=5),
            "10 دقائق": timedelta(minutes=10),
            "7 أيام": timedelta(days=7),
            "15 يوم": timedelta(days=15),
            "30 يوم": timedelta(days=30),
        }
        duration_text, delta = random.choice(list(random_durations.items()))
        new_expiry += delta
        message_text = f"⌁︙ تم إعطاؤك فترة مجانية عشوائية لمدة **{duration_text}**.\nيمكنك الآن استخدام البوت."
        
    # 3. روليت وهمي (10 دقائق ثابتة)
    elif selection == 'roulette':
        new_expiry += timedelta(minutes=10)
        duration_text = "10 دقائق"
        
        # رسالة الروليت الوهمية
        bot.answer_callback_query(call.id, "🎰 جاري الدوران...", show_alert=False)
        time.sleep(1)
        
        message_text = "🎉 **مبروك!** تم إعطاؤك فترة تجريبية لمده **10 دقائق**.\nيمكنك الآن استخدام البوت."

    vip_users[user_id] = new_expiry.strftime("%Y-%m-%d %H:%M:%S")
    save_vip_users(vip_users)
    
    bot.edit_message_text(
        f"{message_text}\n\n**الصلاحية تنتهي بتاريخ:** {new_expiry.strftime('%Y-%m-%d %H:%M:%S')}\n\nأرسل /start لبدء الاستخدام.", 
        call.message.chat.id, 
        call.message.message_id,
        parse_mode="Markdown"
    )
    
@bot.message_handler(commands=["start"])
def send_welcome(message):
    user_id = message.chat.id
    user_info = message.from_user
    
    bot.clear_step_handler_by_chat_id(user_id)
    if user_id != ADMIN_ID:
        vip_users = load_vip_users()
        user_id_str = str(user_id)
        
        if user_id_str not in vip_users:
            alert_msg = f"🔔 **مستخدم جديد دخل البوت!**\n"
            alert_msg += f"• **الاسم:** {user_info.full_name}\n"
            alert_msg += f"• **اليوزر:** @{user_info.username or 'لا يوجد'}\n"
            alert_msg += f"• **الآيدي:** `{user_id}`"
            try:
                bot.send_message(ADMIN_ID, alert_msg, parse_mode="Markdown")
            except: pass
        
        if user_id_str not in vip_users or vip_users[user_id_str] == "not_vip_yet" or vip_users[user_id_str] == "expired":
            vip_users[user_id_str] = vip_users.get(user_id_str, "not_vip_yet")
            save_vip_users(vip_users)


    if not check_forced_subscribe(user_id):
        bot.send_message(
            user_id, 
            "⚠️ **يجب عليك الاشتراك في القناة التالية أولاً لاستخدام البوت:**",
            reply_markup=forced_subscribe_markup(),
            parse_mode="Markdown"
        )
        return

    if user_id != ADMIN_ID and not is_vip(user_id):
        bot.send_message(
            user_id, 
            "👑 **مرحباً بك! البوت يعمل بنظام اشتراك VIP.**\nالرجاء الاشتراك أو بدء فترة تجريبية للاستفادة من جميع الميزات:",
            reply_markup=get_trial_menu(user_id),
            parse_mode="Markdown"
        )
        return

    bot.send_message(user_id, "⌁︙ مرحباً بك في لوحة التحكم :", reply_markup=main_menu(user_id))


@bot.callback_query_handler(func=lambda call: call.data == "check_sub_and_continue")
def handle_check_sub(call):
    user_id = call.from_user.id
    if check_forced_subscribe(user_id):
        # 1. إجابة على الكول باك
        bot.answer_callback_query(call.id, "✅ تم تأكيد اشتراكك بنجاح. يمكنك استخدام البوت الآن.")
                
        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
        except Exception:
            pass
            
        # 3. نستدعي /start مرة أخرى للتحقق من VIP وإرسال القائمة الرئيسية
        send_welcome(call.message) 
    else:
        bot.answer_callback_query(call.id, "❌ لم يتم تأكيد اشتراكك بعد. تأكد من الانضمام للقناة ثم حاول مرة أخرى.", show_alert=True)
        bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=forced_subscribe_markup())

# معالج التحقق من VIP قبل استخدام أي قائمة رئيسية (مع استثناء المطور)
# تم تعديل هذا المعالج لاستثناء الـ Callbacks الخاصة بالتجربة الجديدة (trial_select_)
@bot.callback_query_handler(func=lambda call: not call.data.startswith("trial_select_") and call.data in ["back", "current_status", "account_menu", "group_menu", "klaish_menu", "autopost_settings_menu", "start_autopost", "stop_autopost", "create_groups", "vip_status", "admin_panel", "add_account", "show_accounts_delete", "check_accounts", "add_target_group", "delete_target_group", "add_klaish", "delete_klaish", "set_autopost_mode", "set_autopost_interval", "mode_random", "mode_specific", "show_admin_stats", "manage_vip_by_id", "create_vip_code", "broadcast_users", "use_vip_code", "cancel_vip_code", "request_private_broadcast", "stop_private_broadcast", "session_file_not_supported", 
# 💡 إضافة Callbacks الرد التلقائي
"autoreply_menu", "set_welcome_message", "toggle_autoreply_on", "toggle_autoreply_off"]) 
def check_vip_and_handle_callback(call):
    user_id = call.from_user.id

    # 🛑 الاستثناء للمطور (ADMIN_ID)
    if user_id != ADMIN_ID:
        # 1. التحقق من الاشتراك الإجباري أولاً
        if not check_forced_subscribe(user_id):
            bot.answer_callback_query(call.id, "⚠️ يجب الاشتراك في القناة الإجبارية أولاً.", show_alert=True)
            return

        # 2. التحقق من VIP
        if not is_vip(user_id) and call.data not in ["use_vip_code", "cancel_vip_code"]: # استثناء قائمة VIP/كود VIP
            bot.answer_callback_query(call.id, "👑 هذه الميزة مخصصة لمشتركي VIP فقط.", show_alert=True)
            
            # محاولة تعديل الرسالة إلى قائمة VIP المطلوبة
            try:
                bot.edit_message_text(
                    "👑 **مرحباً بك! البوت يعمل بنظام اشتراك VIP.**\nالرجاء الاشتراك أو بدء فترة تجريبية للاستفادة من جميع الميزات:",
                    call.message.chat.id,
                    call.message.message_id,
                    reply_markup=get_trial_menu(user_id),
                    parse_mode="Markdown"
                )
            except Exception:
                 # إذا لم يمكن التعديل، نرسل رسالة VIP جديدة
                 bot.send_message(
                    call.message.chat.id, 
                    "👑 **مرحباً بك! البوت يعمل بنظام اشتراك VIP.**\nالرجاء الاشتراك أو بدء فترة تجريبية للاستفادة من جميع الميزات:",
                    reply_markup=get_trial_menu(user_id),
                    parse_mode="Markdown"
                )
            return

    # إذا كان المستخدم هو المطور أو كان VIP: استمر في معالجة النداء
    
    # ----------------- معالجة الـ Callbacks -----------------
    if call.data == "back":
        go_back(call)
    elif call.data == "current_status":
        handle_current_status(call)
    elif call.data == "account_menu":
        handle_account_menu(call)
    elif call.data == "group_menu":
        handle_group_menu(call)
    elif call.data == "klaish_menu":
        handle_klaish_menu(call)
    elif call.data == "autopost_settings_menu":
        handle_autopost_settings_menu(call)
    elif call.data in ["start_autopost", "stop_autopost"]:
        toggle_autopost(call)
    elif call.data == "create_groups":
        handle_groups_main_menu(call)
    elif call.data == "vip_status":
        handle_vip_status(call)
    elif call.data == "admin_panel":
        handle_admin_panel(call)
    elif call.data == "add_account":
        handle_add(call)
    elif call.data == "show_accounts_delete":
        handle_show_accounts_delete(call)
    elif call.data == "check_accounts":
        handle_check_accounts(call)
    elif call.data == "add_target_group":
        request_target_group(call)
    elif call.data == "delete_target_group":
        handle_delete_target_group(call)
    elif call.data == "add_klaish":
        request_add_klaish(call)
    elif call.data == "delete_klaish":
        handle_delete_klaish(call)
    elif call.data == "set_autopost_mode":
        handle_set_autopost_mode(call)
    elif call.data == "set_autopost_interval":
        request_autopost_interval(call)
    elif call.data.startswith("mode_"): # معالجة تعيين الوضع
        process_set_autopost_mode(call)
    elif call.data == "show_admin_stats": # 🛑 جديد: الإحصائيات
        handle_admin_stats(call)
    elif call.data == "manage_vip_by_id":
        request_vip_management(call)
    elif call.data == "create_vip_code":
        request_vip_code_creation(call)
    elif call.data == "broadcast_users":
        request_broadcast_message(call)
    elif call.data == "use_vip_code": # معالج استخدام الكود
        request_vip_code(call)
    elif call.data == "cancel_vip_code": # معالج إلغاء الكود
        cancel_vip_code_entry(call)
    # 📢 معالجات الإذاعة الخاصة الجديدة
    elif call.data == "request_private_broadcast":
        handle_private_broadcast_main_menu(call)
    elif call.data == "stop_private_broadcast":
        handle_stop_private_broadcast(call)
    elif call.data == "session_file_not_supported":
        handle_file_not_supported(call)
    # 💡 معالجات الرد التلقائي الجديدة
    elif call.data == "autoreply_menu":
        handle_autoreply_menu(call)
    elif call.data == "set_welcome_message":
        request_welcome_message(call)
    elif call.data in ["toggle_autoreply_on", "toggle_autoreply_off"]:
        toggle_autoreply(call)


@bot.callback_query_handler(func=lambda call: call.data == "vip_status")
def handle_vip_status(call):
    """عرض حالة VIP في رسالة منبثقة."""
    status = get_vip_expiry_text(call.from_user.id)
    bot.answer_callback_query(call.id, f"👑 حالة اشتراكك: {status}", show_alert=True)

# ----------------- منطق استخدام كود VIP -----------------

@bot.callback_query_handler(func=lambda call: call.data == "use_vip_code")
def request_vip_code(call):
    """طلب كود التفعيل من المستخدم."""
    if not check_forced_subscribe(call.from_user.id):
        bot.answer_callback_query(call.id, "⚠️ يجب الاشتراك في القناة الإجبارية أولاً.", show_alert=True)
        return

    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("‹ إلغاء ›", callback_data="cancel_vip_code"))
    bot.edit_message_text(
        "📝 **أرسل كود تفعيل VIP الآن:**",
        call.message.chat.id,
        call.message.message_id,
        reply_markup=markup,
        parse_mode="Markdown"
    )
    bot.register_next_step_handler_by_chat_id(call.message.chat.id, process_vip_code)

@bot.callback_query_handler(func=lambda call: call.data == "cancel_vip_code")
def cancel_vip_code_entry(call):
    # 🛑 إضافة: مسح معالج الخطوة التالي لضمان عدم التعليق
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    
    # رسالة العودة إلى قائمة VIP
    bot.edit_message_text(
        "👑 **مرحباً بك! البوت يعمل بنظام اشتراك VIP.**\nالرجاء الاشتراك أو بدء فترة تجريبية للاستفادة من جميع الميزات:",
        call.message.chat.id,
        call.message.message_id,
        reply_markup=get_trial_menu(call.from_user.id), # 🛑 العودة لقائمة التجربة
        parse_mode="Markdown"
    )

def process_vip_code(message):
    """معالجة الكود المُدخل."""
    user_id = str(message.chat.id)
    code = message.text.strip()
    vip_codes = load_vip_codes()
    vip_users = load_vip_users()
    
    if code in vip_codes:
        days_or_lifetime = vip_codes[code]
        
        # حذف الكود بعد الاستخدام لمرة واحدة
        del vip_codes[code]
        save_vip_codes(vip_codes)

        # حساب تاريخ الانتهاء
        if days_or_lifetime == "lifetime":
            vip_users[user_id] = "lifetime"
            expiry_text = "دائم (مدى الحياة)!"
        else:
            try:
                days = int(days_or_lifetime)
                
                # استخدام وقت الانتهاء الحالي إذا كان ما يزال سارياً (لتراكم الأيام)
                current_expiry = datetime.now()
                current_expiry_str = vip_users.get(user_id)
                
                if current_expiry_str not in ["lifetime", "not_vip_yet", None]:
                     try:
                         temp_expiry = datetime.strptime(current_expiry_str, "%Y-%m-%d %H:%M:%S")
                         if temp_expiry > datetime.now():
                              current_expiry = temp_expiry
                     except:
                         pass
                
                new_expiry = current_expiry + timedelta(days=days)
                vip_users[user_id] = new_expiry.strftime("%Y-%m-%d %H:%M:%S")
                expiry_text = f"لمدة **{days} يوم**. ينتهي بتاريخ **{new_expiry.strftime('%Y-%m-%d')}**"

            except ValueError:
                bot.send_message(message.chat.id, "❌ خطأ داخلي في الكود، يرجى التواصل مع المشرف.", reply_markup=get_trial_menu(message.chat.id))
                return
        
        save_vip_users(vip_users)
        bot.send_message(
            message.chat.id, 
            f"✅ **تهانينا! تم تفعيل اشتراك VIP بنجاح**\nالاشتراك: {expiry_text}",
            reply_markup=main_menu(message.chat.id),
            parse_mode="Markdown"
        )
        
    else:
        bot.send_message(
            message.chat.id, 
            "❌ **الكود الذي أرسلته غير صحيح أو تم استخدامه مسبقاً.**\nالرجاء إرسال الكود الصحيح الآن، أو اضغط إلغاء.",
            reply_markup=InlineKeyboardMarkup().add(InlineKeyboardButton("‹ إلغاء ›", callback_data="cancel_vip_code"))
        )
        bot.register_next_step_handler_by_chat_id(message.chat.id, process_vip_code)

@bot.callback_query_handler(func=lambda call: call.data == "admin_panel")
def handle_admin_panel(call, edit_msg=True): 
    if call and call.from_user.id != ADMIN_ID:
        bot.answer_callback_query(call.id, "❌ أنت لست المشرف.", show_alert=True)
        return
        
    markup = InlineKeyboardMarkup()
    markup.row(
        InlineKeyboardButton("📢 إرسال إذاعة للمستخدمين", callback_data="broadcast_users"),
        InlineKeyboardButton("👑 تفعيل/إلغاء VIP بـ الآيدي", callback_data="manage_vip_by_id")
    )
    markup.row(
        InlineKeyboardButton("🔑 صنع كود VIP جديد", callback_data="create_vip_code"),
        InlineKeyboardButton("📊 إحصائيات البوت", callback_data="show_admin_stats")
    )
    markup.add(InlineKeyboardButton("‹ رجوع ›", callback_data="back"))
    
    text = "🛠️ **لوحة تحكم المشرف**"
    
    if call and edit_msg:
         bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode="Markdown")
         return
         
    return markup 

@bot.callback_query_handler(func=lambda call: call.data == "show_admin_stats")
def handle_admin_stats(call):
    if call.from_user.id != ADMIN_ID: return
    
    vip_users = load_vip_users()
    sessions = load_sessions()
    
    total_users = len(vip_users)
    
    vip_count = 0
    for user_id_str, expiry_date_str in vip_users.items():
        if expiry_date_str == "lifetime":
            vip_count += 1
            continue
        try:
            expiry_date = datetime.strptime(expiry_date_str, "%Y-%m-%d %H:%M:%S")
            if expiry_date > datetime.now():
                vip_count += 1
        except ValueError:
            pass
            
    total_sessions = len(sessions)
    
    stats_text = (
        "📊 **إحصائيات البوت:**\n\n"
        f"• **إجمالي المستخدمين (من دخلوا البوت):** `{total_users}`\n"
        f"• **عدد المشتركين الـ VIP (السارية):** `{vip_count}`\n"
        f"• **عدد الجلسات المضافة (Sessions):** `{total_sessions}`"
    )
    
    markup = InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton("‹ رجوع ›", callback_data="admin_panel"))
    
    bot.edit_message_text(
        stats_text,
        call.message.chat.id,
        call.message.message_id,
        reply_markup=markup,
        parse_mode="Markdown"
    )

@bot.callback_query_handler(func=lambda call: call.data == "broadcast_users")
def request_broadcast_message(call):
    if call.from_user.id != ADMIN_ID: return

    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("‹ إلغاء ›", callback_data="admin_panel"))
    bot.edit_message_text(
        "📢 **أرسل الرسالة التي تريد إذاعتها لجميع مستخدمي البوت:**\n(يمكن أن تكون نص أو صورة أو فيديو)",
        call.message.chat.id,
        call.message.message_id,
        reply_markup=markup,
        parse_mode="Markdown"
    )
    bot.register_next_step_handler_by_chat_id(call.message.chat.id, process_broadcast)

def process_broadcast(message):
    if message.chat.id != ADMIN_ID: return

    vip_users = load_vip_users()
    user_ids = [int(uid) for uid in vip_users.keys() if uid.isdigit() and uid != str(ADMIN_ID)]
    
    sent_count = 0
    blocked_count = 0
    
    def run_broadcast():
        nonlocal sent_count, blocked_count
        
        for user_id in user_ids:
            try:
                bot.forward_message(user_id, message.chat.id, message.message_id)
                sent_count += 1
                time.sleep(0.1) 

            except telebot.apihelper.ApiTelegramException as e:
                if "bot was blocked by the user" in str(e) or "chat not found" in str(e):
                    blocked_count += 1
            except Exception as e:
                pass 
        
        bot.send_message(
            ADMIN_ID,
            f"✅ **انتهت عملية الإذاعة!**\n\n"
            f"• **المُرسلة بنجاح:** {sent_count}\n"
            f"• **المحظورة/فشلت:** {blocked_count}\n"
            f"• **إجمالي المستخدمين (باستثناء المشرف):** {len(user_ids)}",
            reply_markup=handle_admin_panel(None, edit_msg=False),
            parse_mode="Markdown"
        )
        
    threading.Thread(target=run_broadcast).start()
    
    bot.send_message(ADMIN_ID, "📢 **بدأت عملية الإذاعة في الخلفية...**", reply_markup=InlineKeyboardMarkup().add(InlineKeyboardButton("‹ رجوع ›", callback_data="admin_panel")), parse_mode="Markdown")

@bot.callback_query_handler(func=lambda call: call.data == "manage_vip_by_id")
def request_vip_management(call):
    if call.from_user.id != ADMIN_ID: return
    
    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("‹ إلغاء ›", callback_data="admin_panel"))
    prompt = "👑 **أرسل الآن آيدي المستخدم متبوعاً بـ مدة الاشتراك بالأيام:**\n\n"
    prompt += "`[الآيدي] [المدة بالأيام]`\n**مثال:** `7839322468 30` (لتفعيل 30 يوم)\n\n"
    prompt += "• **لتفعيل دائم:** `[الآيدي] lifetime`\n"
    prompt += "• **لإلغاء VIP:** `[الآيدي] 0`"
    
    bot.edit_message_text(prompt, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode="Markdown")
    bot.register_next_step_handler_by_chat_id(call.message.chat.id, process_vip_management)

def process_vip_management(message):
    if message.chat.id != ADMIN_ID: return
    
    try:
        parts = message.text.strip().split()
        user_id_to_manage = parts[0]
        duration = parts[1].lower()
        
        vip_users = load_vip_users()
        
        if duration == '0':
            if user_id_to_manage in vip_users and vip_users[user_id_to_manage] not in ["not_vip_yet"]:
                vip_users[user_id_to_manage] = "not_vip_yet"
                save_vip_users(vip_users)
                bot.send_message(ADMIN_ID, f"✅ **تم إلغاء اشتراك VIP للمستخدم آيدي:** `{user_id_to_manage}`.", reply_markup=handle_admin_panel(None, edit_msg=False), parse_mode="Markdown")
            else:
                bot.send_message(ADMIN_ID, f"⚠️ **المستخدم آيدي:** `{user_id_to_manage}` **ليس لديه اشتراك VIP أصلاً.**", reply_markup=handle_admin_panel(None, edit_msg=False), parse_mode="Markdown")
            return

        elif duration == 'lifetime':
            vip_users[user_id_to_manage] = "lifetime"
            save_vip_users(vip_users)
            bot.send_message(ADMIN_ID, f"✅ **تم تفعيل اشتراك VIP دائم للمستخدم آيدي:** `{user_id_to_manage}`.", reply_markup=handle_admin_panel(None, edit_msg=False), parse_mode="Markdown")
            return
            
        # 3. تفعيل اشتراك بعدد الأيام
        days = int(duration)
        if days < 1: raise ValueError("Invalid days")

        current_expiry = datetime.now()
        
        if user_id_to_manage in vip_users and vip_users[user_id_to_manage] not in ["lifetime", "not_vip_yet"]:
             try:
                 current_expiry = datetime.strptime(vip_users[user_id_to_manage], "%Y-%m-%d %H:%M:%S")
                 if current_expiry < datetime.now(): 
                     current_expiry = datetime.now()
             except:
                 current_expiry = datetime.now()
        
        new_expiry = current_expiry + timedelta(days=days)
        vip_users[user_id_to_manage] = new_expiry.strftime("%Y-%m-%d %H:%M:%S")
        save_vip_users(vip_users)
        
        bot.send_message(
            ADMIN_ID, 
            f"✅ **تم تفعيل {days} يوم VIP للمستخدم آيدي:** `{user_id_to_manage}`.\n**الانتهاء:** {new_expiry.strftime('%Y-%m-%d')}",
            reply_markup=handle_admin_panel(None, edit_msg=False),
            parse_mode="Markdown"
        )
        
    except (IndexError, ValueError):
        bot.send_message(ADMIN_ID, "❌ **صيغة الأمر غير صحيحة!** تأكد من إرسال: `[الآيدي] [المدة بالأيام/lifetime/0]`", reply_markup=handle_admin_panel(None, edit_msg=False), parse_mode="Markdown")

@bot.callback_query_handler(func=lambda call: call.data == "create_vip_code")
def request_vip_code_creation(call):
    if call.from_user.id != ADMIN_ID: return

    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("‹ إلغاء ›", callback_data="admin_panel"))
    prompt = "🔑 **أرسل عدد الأيام المراد تفعيلها بهذا الكود:**\n"
    prompt += "مثال: `30` (لتفعيل 30 يوم)\n\n"
    prompt += "• **لتفعيل دائم:** أرسل `lifetime`"
    
    bot.edit_message_text(prompt, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode="Markdown")
    bot.register_next_step_handler_by_chat_id(call.message.chat.id, process_vip_code_creation)

def process_vip_code_creation(message):
    if message.chat.id != ADMIN_ID: return

    duration_input = message.text.strip().lower()
    
    if duration_input == "lifetime":
        duration = "lifetime"
    else:
        try:
            days = int(duration_input)
            if days < 1: raise ValueError("Invalid days")
            duration = days
        except ValueError:
            bot.send_message(ADMIN_ID, "❌ **مدة غير صالحة!** الرجاء إرسال عدد صحيح موجب من الأيام أو `lifetime`.", reply_markup=handle_admin_panel(None, edit_msg=False), parse_mode="Markdown")
            return
            
    code = ''.join(random.choices('ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789', k=10))
    
    vip_codes = load_vip_codes()
    vip_codes[code] = duration
    save_vip_codes(vip_codes)
    
    duration_text = "دائم (مدى الحياة)" if duration == "lifetime" else f"{duration} يوم"

    bot.send_message(
        ADMIN_ID,
        f"✅ **تم صنع كود تفعيل VIP بنجاح!**\n\n"
        f"• **الكود:** `{code}`\n"
        f"• **المدة:** {duration_text}\n\n"
        f"*(تم حفظ الكود، سيتم حذفه تلقائياً بعد استخدامه لمرة واحدة.)*",
        reply_markup=handle_admin_panel(None, edit_msg=False),
        parse_mode="Markdown"
    )

@bot.callback_query_handler(func=lambda call: call.data == "back")
def go_back(call):
    bot.edit_message_text(
        "⌁︙ مرحباً بك في لوحة التحكم :",
        call.message.chat.id,
        call.message.message_id,
        reply_markup=main_menu(call.message.chat.id)
    )

@bot.callback_query_handler(func=lambda call: call.data == "current_status")
def handle_current_status(call):
    chat_id = str(call.message.chat.id)
    load_autopost_settings()
    settings = AUTOPOST_SETTINGS.get(chat_id, {})
    status = settings.get("enabled", False)
    status_text = "✅ مُفعّل" if status else "❌ مُوقف"
    
    bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=main_menu(int(chat_id)))
    bot.answer_callback_query(call.id, f"⌁︙ حالة النشر: {status_text}. (تم تحديث القائمة)")

def account_management_menu(chat_id):
    sessions = load_sessions()
    user_sessions = [s for s in sessions if s.get("user_id") == chat_id]
    
    is_broadcasting = PRIVATE_BROADCAST_FLAGS.get(chat_id, False)

    text = f"⌁︙ الحسابات المضافة: **{len(user_sessions)}**"
    
    markup = InlineKeyboardMarkup()
    markup.row(
        InlineKeyboardButton("🔐 إضافة حساب (تسجيل دخول)", callback_data="add_account"),
        InlineKeyboardButton("📁 رفع ملف جلسة (غير مدعوم حاليًا)", callback_data="session_file_not_supported")
    )
    markup.row(
        InlineKeyboardButton("🗑 حذف حساب", callback_data="show_accounts_delete"),
        InlineKeyboardButton("🔍 فحص الحسابات", callback_data="check_accounts")
    )

    # 📢 إضافة زر الإذاعة أو الإيقاف
    if user_sessions: 
        if is_broadcasting:
            markup.add(InlineKeyboardButton("❌ إيقاف الإذاعة الخاصة", callback_data="stop_private_broadcast"))
        else:
            markup.add(InlineKeyboardButton("📢 إذاعة للخاص عبر الجلسات", callback_data="request_private_broadcast")) 
        
    markup.add(InlineKeyboardButton("‹ رجوع ›", callback_data="back"))
    return text, markup

@bot.callback_query_handler(func=lambda call: call.data == "account_menu")
def handle_account_menu(call):
    text, markup = account_management_menu(call.message.chat.id)
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode="Markdown")

@bot.callback_query_handler(func=lambda call: call.data == "session_file_not_supported")
def handle_file_not_supported(call):
    bot.answer_callback_query(call.id, "⚠️ رفع ملف الجلسة غير مدعوم حاليًا. الرجاء استخدام (تسجيل دخول) فقط.", show_alert=True)

@bot.callback_query_handler(func=lambda call: call.data == "add_account")
def handle_add(call):
    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("‹ رجوع ›", callback_data="account_menu"))
    bot.edit_message_text("⌁︙ ارسل لي جلسة ( تليثون )", call.message.chat.id, call.message.message_id, reply_markup=markup)
    bot.register_next_step_handler_by_chat_id(call.message.chat.id, lambda m: process_session(m, call.from_user.id))

def process_session(message, user_id):
    if not message.text:
         bot.send_message(message.chat.id, "❌ الرجاء إرسال نص الجلسة فقط، وليس وسائط.", reply_markup=account_management_menu(user_id)[1])
         return
         
    session = message.text.strip()
    
    async def validate_and_save():
        try:
            client = TelegramClient(StringSession(session), API_ID, API_HASH)
            await client.connect()
            if not await client.is_user_authorized():
                await client.disconnect()
                bot.send_message(message.chat.id, "⌁︙الجلسة غير مفعّلة .", reply_markup=account_management_menu(user_id)[1])
                return
            
            user = await client.get_me()
            save_session(session, user_id)
            await client.disconnect()
            
            user_info = f"@{user.username or 'لا يوجد يوزر'}"
            bot.send_message(message.chat.id, f"⌁︙تم تسجيل الدخول : {user.first_name or 'حساب'} {user_info}", reply_markup=account_management_menu(user_id)[1])
        except Exception as e:
            bot.send_message(message.chat.id, f"خطأ في التحقق من الجلسة: {str(e)}", reply_markup=account_management_menu(user_id)[1])

    asyncio.run(validate_and_save())

@bot.callback_query_handler(func=lambda call: call.data == "show_accounts_delete")
def handle_show_accounts_delete(call):
    sessions = load_sessions()
    user_sessions = [s for s in sessions if s.get("user_id") == call.from_user.id]

    markup = InlineKeyboardMarkup()
    if not user_sessions:
        markup.add(InlineKeyboardButton("‹ رجوع ›", callback_data="account_menu"))
        bot.edit_message_text("⌁︙لا توجد حسابات لحذفها.", call.message.chat.id, call.message.message_id, reply_markup=markup)
        return

    for i, session in enumerate(user_sessions):
        session_id_preview = session['session'][:10] + "..."
        markup.add(InlineKeyboardButton(f"حساب {i+1} ({session_id_preview})", callback_data=f"delete_acc_confirm_{i}"))
        
    markup.add(InlineKeyboardButton("‹ رجوع ›", callback_data="account_menu"))
    bot.edit_message_text("⌁︙اختر الحساب لحذفه:", call.message.chat.id, call.message.message_id, reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("delete_acc_confirm_"))
def delete_account(call):
    index = int(call.data.split("_")[-1])
    all_sessions = load_sessions()
    user_sessions = [s for s in all_sessions if s.get("user_id") == call.from_user.id]
    
    if index < len(user_sessions):
        session_to_delete = user_sessions[index]
        all_sessions.remove(session_to_delete)
        save_json(SESSIONS_FILE, all_sessions)
        bot.answer_callback_query(call.id, "⌁︙تم حذف الحساب بنجاح")
    else:
        bot.answer_callback_query(call.id, "⌁︙فشل في العثور على الحساب", show_alert=True)

    handle_show_accounts_delete(call) 

@bot.callback_query_handler(func=lambda call: call.data == "check_accounts")
def handle_check_accounts(call):
    chat_id = call.message.chat.id
    sessions = load_sessions()
    user_sessions = [s for s in sessions if s.get("user_id") == chat_id]
    
    if not user_sessions:
        bot.answer_callback_query(call.id, "⌁︙لا توجد حسابات للفحص.", show_alert=True)
        return
    
    bot.answer_callback_query(call.id, f"⌁︙جارٍ فحص {len(user_sessions)} حساب...")
    
    results = []
    
    def run_check_account(session_string):
        async def check_account():
            try:
                client = TelegramClient(StringSession(session_string), API_ID, API_HASH)
                await client.connect()
                
                if await client.is_user_authorized():
                    user = await client.get_me()
                    await client.disconnect()
                    return f"✅ فعال: {user.first_name} (@{user.username or 'لا يوزر'})"
                else:
                    await client.disconnect()
                    return f"❌ غير فعال: (يتطلب تسجيل دخول جديد)"
            except SessionPasswordNeededError:
                return f"⚠️ يتطلب كلمة مرور: (تحقق بخطوتين)"
            except Exception as e:
                return f"❌ خطأ: {type(e).__name__}"

        results.append(asyncio.run(check_account()))

    threads = []
    for session in user_sessions:
        t = threading.Thread(target=run_check_account, args=(session['session'],))
        threads.append(t)
        t.start()

    for t in threads:
        t.join()

    response_text = "⌁︙ **نتائج فحص الحسابات:**\n\n" + "\n".join(results)
    bot.send_message(chat_id, response_text, parse_mode="Markdown")

@bot.callback_query_handler(func=lambda call: call.data == "request_private_broadcast")
def handle_private_broadcast_main_menu(call):
    chat_id = call.message.chat.id
    sessions = load_sessions()
    user_sessions = [s for s in sessions if s.get("user_id") == chat_id]
    
    if not user_sessions:
        bot.answer_callback_query(call.id, "⚠️ يجب إضافة حساب (جلسة) أولاً لتمكين الإذاعة.", show_alert=True)
        return

    is_broadcasting = PRIVATE_BROADCAST_FLAGS.get(chat_id, False)
    if is_broadcasting:
        bot.answer_callback_query(call.id, "⚠️ الإذاعة جارية بالفعل. اضغط 'إيقاف الإذاعة الخاصة' لإنهاء العملية.", show_alert=True)
        text, markup = account_management_menu(chat_id)
        bot.edit_message_text(text, chat_id, call.message.message_id, reply_markup=markup, parse_mode="Markdown")
        return

    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("‹ إلغاء ›", callback_data="account_menu"))
    bot.edit_message_text(
        "📢 **أرسل الرسالة (الكليشة) التي تريد إذاعتها للخاص الآن:**\n(سيتم الإرسال لجميع أعضائك/محادثاتك الخاصة عبر الجلسات المُضافة)",
        chat_id,
        call.message.message_id,
        reply_markup=markup,
        parse_mode="Markdown"
    )
    bot.register_next_step_handler_by_chat_id(chat_id, process_private_broadcast_message)

@bot.callback_query_handler(func=lambda call: call.data == "stop_private_broadcast")
def handle_stop_private_broadcast(call):
    chat_id = call.message.chat.id
    PRIVATE_BROADCAST_FLAGS[chat_id] = False 

    bot.answer_callback_query(call.id, "⌁︙تم طلب الإيقاف. سيتم إيقاف الإذاعة بعد الانتهاء من الإرسال الحالي.")
    
    text, markup = account_management_menu(chat_id)
    bot.edit_message_text(text, chat_id, call.message.message_id, reply_markup=markup, parse_mode="Markdown")

def process_private_broadcast_message(message):
    chat_id = message.chat.id
    
    if not message.text:
         bot.send_message(chat_id, "❌ الرجاء إرسال **نص الكليشة فقط** للبدء.", reply_markup=account_management_menu(chat_id)[1])
         return

    sessions = load_sessions()
    user_sessions = [s for s in sessions if s.get("user_id") == chat_id]
    
    if not user_sessions:
        bot.send_message(chat_id, "❌ لم يتم العثور على جلسات، يرجى إعادة الإضافة.", reply_markup=account_management_menu(chat_id)[1])
        return

    bot.send_message(chat_id, "📢 **بدأت عملية الإذاعة للخاص في الخلفية...**", reply_markup=account_management_menu(chat_id)[1], parse_mode="Markdown")

    threading.Thread(
        target=run_private_broadcast_thread, 
        args=(chat_id, user_sessions, message.text), 
        daemon=True
    ).start()

def safe_send_message(target_chat_id, text, parse_mode="Markdown"):
    try:
        bot.send_message(target_chat_id, text, parse_mode=parse_mode)
    except telebot.apihelper.ApiTelegramException as e:
        if e.error_code == 400 and "can't parse entities" in e.description:            
            plain_text = text.replace("*", "").replace("`", "").replace("_", "").replace("[", "").replace("]", "")
            try:
                bot.send_message(target_chat_id, "⚠️ **تنبيه:** فشل عرض التنسيق في الرسالة. النص الأصلي:\n\n" + plain_text, parse_mode=None)
            except Exception:
                pass
        else:
            raise e
    except Exception:
        pass


def run_private_broadcast_thread(chat_id, user_sessions, message_text):
    total_sent = 0
    total_failed = 0
    
    PRIVATE_BROADCAST_FLAGS[chat_id] = True 
    
    for sess in user_sessions:
        session_string = sess["session"]

        if not PRIVATE_BROADCAST_FLAGS.get(chat_id, False):
            safe_send_message(chat_id, "⌁︙تم إيقاف عملية الإذاعة الخاصة بواسطة المستخدم.", parse_mode="Markdown")
            break

        async def async_private_broadcast():
            nonlocal total_sent, total_failed
            client = None
            sent_in_session = 0
            
            try:
                client = TelegramClient(StringSession(session_string), API_ID, API_HASH)
                await client.connect()
                
                if not await client.is_user_authorized():
                    await client.disconnect()
                    safe_send_message(chat_id, "⚠️ **تنبيه:** جلسة غير فعالة. فشل الإذاعة بها.", parse_mode="Markdown")
                    return

                user = await client.get_me()
                
                safe_send_message(chat_id, f"🔗 **بدء الإذاعة للحساب:** {user.first_name} (@{user.username or 'لا يوزر'})", parse_mode="Markdown")

                dialogs = await client.get_dialogs()
                
                self_user_id = user.id 
                
                for dialog in dialogs:
                    if not PRIVATE_BROADCAST_FLAGS.get(chat_id, False): 
                        return 

                    if dialog.is_user and dialog.id != self_user_id:
                        entity = dialog.entity
                        if entity and not entity.bot: 
                            try:
                                await client.send_message(dialog.entity, message_text, parse_mode='html') 
                                sent_in_session += 1
                                total_sent += 1                                
                                await asyncio.sleep(random.uniform(2.0, 5.0)) 
                            except FloodWaitError as fwe:
                                safe_send_message(
                                    chat_id, 
                                    f"⚠️ **تنبيه FloodWait:** تم إيقاف الإرسال مؤقتاً للحساب @{user.username or user.first_name} بسبب حظر التلجرام. سيتم استئناف الإرسال بعد {fwe.seconds} ثانية.", 
                                    parse_mode="Markdown"
                                )
                                await asyncio.sleep(fwe.seconds + 5)
                                total_failed += 1
                            except Exception:
                                total_failed += 1

                safe_send_message(chat_id, f"✅ **انتهاء الإذاعة للحساب:** {user.first_name}. **المُرسلة:** {sent_in_session}", parse_mode="Markdown")


            except Exception as e:
                safe_send_message(chat_id, f"❌ **خطأ عام في الإذاعة:** {str(e)}", parse_mode="Markdown")
            finally:
                if client:
                    await client.disconnect()

        asyncio.run(async_private_broadcast())

        if not PRIVATE_BROADCAST_FLAGS.get(chat_id, False):
            break

    is_stopped_manually = not PRIVATE_BROADCAST_FLAGS.get(chat_id, False)
    PRIVATE_BROADCAST_FLAGS[chat_id] = False
    if not is_stopped_manually:
        safe_send_message(
            chat_id,
            f"🎉 **انتهت عملية الإذاعة للخاص بالكامل!**\n\n• **المجموع الكلي المُرسل بنجاح:** `{total_sent}`\n• **المجموع الكلي الفشل/الحظر:** `{total_failed}`",
            parse_mode="Markdown"
        )
    else:
        safe_send_message(
            chat_id,
            f"🛑 **تم إيقاف الإذاعة يدوياً.**\n\n• **المجموع الكلي المُرسل حتى التوقف:** `{total_sent}`\n• **المجموع الكلي الفشل/الحظر:** `{total_failed}`",
            parse_mode="Markdown"
        )

def group_management_menu(chat_id):
    load_autopost_settings()
    settings = AUTOPOST_SETTINGS.get(str(chat_id), {})
    groups = settings.get("target_groups", [])
    
    text = f"⌁︙ المجموعات المستهدفة: **{len(groups)}**\n\n"
    if groups:
        for i, group in enumerate(groups):
            text += f"*{i+1}.* `{group}`\n"
    else:
        text += "لا توجد مجموعات مُضافة."
        
    markup = InlineKeyboardMarkup()
    markup.row(
        InlineKeyboardButton("➕ إضافة مجموعة", callback_data="add_target_group"),
        InlineKeyboardButton("➖ حذف مجموعة", callback_data="delete_target_group")
    )
    markup.add(InlineKeyboardButton("‹ رجوع ›", callback_data="back"))
    return text, markup

@bot.callback_query_handler(func=lambda call: call.data == "group_menu")
def handle_group_menu(call):
    text, markup = group_management_menu(call.message.chat.id)
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode="Markdown")

@bot.callback_query_handler(func=lambda call: call.data == "add_target_group")
def request_target_group(call):
    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("‹ رجوع ›", callback_data="group_menu"))
    prompt = "📝 **أرسل المجموعة المراد إضافتها:**\n\n"
    prompt += "• المعرف: `@username`\n"
    prompt += "• الرابط: `https://t.me/username`\n"
    prompt += "• معرف المجموعة: `-100xxxxxxxx`\n"
    bot.edit_message_text(prompt, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode="Markdown")
    bot.register_next_step_handler_by_chat_id(call.message.chat.id, process_add_target_group)

def process_add_target_group(message):
    chat_id = str(message.chat.id)
    
    if not message.text:
         bot.send_message(message.chat.id, "❌ الرجاء إرسال نص المعرف/الرابط فقط.", reply_markup=group_management_menu(message.chat.id)[1])
         return
         
    group_identifier = message.text.strip()
    
    load_autopost_settings()
    settings = AUTOPOST_SETTINGS.setdefault(chat_id, {"enabled": False, "interval": 3600, "mode": "random", "specific_index": 0, "phrases": [], "target_groups": []})
    
    groups = settings["target_groups"]
    
    # تجنب التكرار
    if group_identifier in groups:
        bot.send_message(message.chat.id, "⚠️ هذه المجموعة مُضافة مسبقاً.", reply_markup=group_management_menu(message.chat.id)[1])
        return

    groups.append(group_identifier)
    save_autopost_settings()

    bot.send_message(message.chat.id, f"✅ تم إضافة المجموعة `{group_identifier}` بنجاح.", reply_markup=group_management_menu(message.chat.id)[1], parse_mode="Markdown")

@bot.callback_query_handler(func=lambda call: call.data == "delete_target_group")
def handle_delete_target_group(call):
    chat_id = str(call.message.chat.id)
    load_autopost_settings()
    settings = AUTOPOST_SETTINGS.get(chat_id, {})
    groups = settings.get("target_groups", [])
    
    if not groups:
        bot.answer_callback_query(call.id, "⌁︙لا توجد مجموعات لحذفها.", show_alert=True)
        handle_group_menu(call)
        return
    
    markup = InlineKeyboardMarkup()
    for i, group in enumerate(groups):
        markup.add(InlineKeyboardButton(f"❌ حذف المجموعة: {group}", callback_data=f"delete_target_group_confirm_{i}"))
        
    markup.add(InlineKeyboardButton("‹ رجوع ›", callback_data="group_menu"))
    bot.edit_message_text("⌁︙اختر المجموعة لحذفها:", call.message.chat.id, call.message.message_id, reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("delete_target_group_confirm_"))
def process_delete_target_group(call):
    chat_id = str(call.message.chat.id)
    index = int(call.data.split("_")[-1])
    
    load_autopost_settings()
    settings = AUTOPOST_SETTINGS.get(chat_id, {})
    groups = settings.get("target_groups", [])
    
    if index < len(groups):
        deleted_group = groups.pop(index)
        save_autopost_settings()
        bot.answer_callback_query(call.id, f"⌁︙تم حذف المجموعة: {deleted_group}")
    else:
        bot.answer_callback_query(call.id, "⌁︙فشل في العثور على المجموعة", show_alert=True)
        
    # تحديث القائمة
    handle_delete_target_group(call) 


# ----------------- 3. إدارة الكلايش (Phrases) -----------------

def klaish_management_menu(chat_id):
    """قائمة إدارة الكلايش."""
    load_autopost_settings()
    settings = AUTOPOST_SETTINGS.get(str(chat_id), {})
    phrases = settings.get("phrases", [])
    
    text = f"⌁︙ عدد الكلايش: **{len(phrases)}**\n\n"
    if phrases:
        for i, phrase in enumerate(phrases):
            text += f"*{i+1}.* {phrase[:50]}...\n"
    else:
        text += "لا توجد كلايش مُضافة."
        
    markup = InlineKeyboardMarkup()
    markup.row(
        InlineKeyboardButton("➕ إضافة كليشة", callback_data="add_klaish"),
        InlineKeyboardButton("➖ حذف كليشة", callback_data="delete_klaish")
    )
    markup.add(InlineKeyboardButton("‹ رجوع ›", callback_data="back"))
    return text, markup

@bot.callback_query_handler(func=lambda call: call.data == "klaish_menu")
def handle_klaish_menu(call):
    text, markup = klaish_management_menu(call.message.chat.id)
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode="Markdown")

@bot.callback_query_handler(func=lambda call: call.data == "add_klaish")
def request_add_klaish(call):
    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("‹ رجوع ›", callback_data="klaish_menu"))
    prompt = "📝 **أرسل الكليشة (النص) الجديدة لإضافتها:**"
    bot.edit_message_text(prompt, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode="Markdown")
    bot.register_next_step_handler_by_chat_id(call.message.chat.id, process_add_klaish)

# 🛑 دالة معالجة الكليشة (تم التعديل للتعامل مع الوسائط)
def process_add_klaish(message):
    chat_id = str(message.chat.id)
    
    # 🛑 التحقق من نوع الرسالة
    if not message.text:
        markup = InlineKeyboardMarkup().add(InlineKeyboardButton("‹ رجوع ›", callback_data="klaish_menu"))
        bot.send_message(
            message.chat.id, 
            "❌ **عذراً، البوت يدعم النصوص فقط ككلايش.**\nالرجاء إرسال نص جديد الآن، أو اضغط رجوع.",
            reply_markup=markup,
            parse_mode="Markdown"
        )
        # 🛑 إعادة تسجيل نفس المعالج لتمكين المستخدم من المحاولة مرة أخرى
        bot.register_next_step_handler_by_chat_id(message.chat.id, process_add_klaish)
        return

    # إذا كانت الرسالة نصية:
    new_klaish = message.text.strip()
    
    load_autopost_settings()
    settings = AUTOPOST_SETTINGS.setdefault(chat_id, {"enabled": False, "interval": 3600, "mode": "random", "specific_index": 0, "phrases": [], "target_groups": []})
    
    settings["phrases"].append(new_klaish)
    save_autopost_settings()

    bot.send_message(message.chat.id, "✅ تم إضافة الكليشة بنجاح.", reply_markup=klaish_management_menu(message.chat.id)[1])

@bot.callback_query_handler(func=lambda call: call.data == "delete_klaish")
def handle_delete_klaish(call):
    chat_id = str(call.message.chat.id)
    load_autopost_settings()
    settings = AUTOPOST_SETTINGS.get(chat_id, {})
    phrases = settings.get("phrases", [])
    
    if not phrases:
        bot.answer_callback_query(call.id, "⌁︙لا توجد كلايش لحذفها.", show_alert=True)
        handle_klaish_menu(call)
        return
    
    markup = InlineKeyboardMarkup()
    for i, phrase in enumerate(phrases):
        preview = phrase[:30] + "..." if len(phrase) > 30 else phrase
        markup.add(InlineKeyboardButton(f"❌ حذف كليشة {i+1}: {preview}", callback_data=f"delete_klaish_confirm_{i}"))
        
    markup.add(InlineKeyboardButton("‹ رجوع ›", callback_data="klaish_menu"))
    bot.edit_message_text("⌁︙اختر الكليشة لحذفها:", call.message.chat.id, call.message.message_id, reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("delete_klaish_confirm_"))
def process_delete_klaish(call):
    chat_id = str(call.message.chat.id)
    index = int(call.data.split("_")[-1])
    
    load_autopost_settings()
    settings = AUTOPOST_SETTINGS.get(chat_id, {})
    phrases = settings.get("phrases", [])
    
    if index < len(phrases):
        deleted_klaish = phrases.pop(index)
        save_autopost_settings()
        bot.answer_callback_query(call.id, "⌁︙تم حذف الكليشة بنجاح.")
    else:
        bot.answer_callback_query(call.id, "⌁︙فشل في العثور على الكليشة", show_alert=True)
        
    # تحديث القائمة
    handle_delete_klaish(call) 

# ----------------- 4. إعدادات النشر -----------------

def autopost_settings_menu(chat_id):
    """قائمة إعدادات النشر."""
    load_autopost_settings()
    settings = AUTOPOST_SETTINGS.get(str(chat_id), {})
    
    mode = settings.get("mode", "random")
    mode_text = "🎲 عشوائي" if mode == "random" else "📑 محدد/تسلسلي"
    interval = settings.get("interval", 3600)
    
    text = "⌁︙ **إعدادات النشر الحالية:**"
    
    markup = InlineKeyboardMarkup()
    
    markup.add(InlineKeyboardButton(f"🎲 وضع الكلايش: {mode_text}", callback_data="set_autopost_mode"))
    markup.add(InlineKeyboardButton(f"⏱ فترة النشر: {interval} ثانية", callback_data="set_autopost_interval"))
    markup.add(InlineKeyboardButton("‹ رجوع ›", callback_data="back"))
    
    return text, markup

@bot.callback_query_handler(func=lambda call: call.data == "autopost_settings_menu")
def handle_autopost_settings_menu(call):
    text, markup = autopost_settings_menu(call.message.chat.id)
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode="Markdown")

@bot.callback_query_handler(func=lambda call: call.data == "set_autopost_mode")
def handle_set_autopost_mode(call):
    markup = InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton("🎲 نشر عشوائي", callback_data="mode_random"))
    markup.add(InlineKeyboardButton("📑 نشر محدد (تسلسلي)", callback_data="mode_specific"))
    markup.add(InlineKeyboardButton("‹ رجوع ›", callback_data="autopost_settings_menu"))
    
    bot.edit_message_text(
        "🎲 **اختر وضع الكلايش:**",
        call.message.chat.id,
        call.message.message_id,
        reply_markup=markup,
        parse_mode="Markdown"
    )

@bot.callback_query_handler(func=lambda call: call.data.startswith("mode_"))
def process_set_autopost_mode(call):
    chat_id = str(call.message.chat.id)
    new_mode = call.data.split("_")[-1]
    
    load_autopost_settings()
    settings = AUTOPOST_SETTINGS.setdefault(chat_id, {"enabled": False, "interval": 3600, "mode": "random", "specific_index": 0, "phrases": [], "target_groups": []})
    
    settings["mode"] = new_mode
    save_autopost_settings()
    
    mode_text = "عشوائي" if new_mode == "random" else "محدد/تسلسلي"
    bot.answer_callback_query(call.id, f"✅ تم تعيين وضع النشر إلى: {mode_text}")
    
    handle_autopost_settings_menu(call)

@bot.callback_query_handler(func=lambda call: call.data == "set_autopost_interval")
def request_autopost_interval(call):
    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("‹ رجوع ›", callback_data="autopost_settings_menu"))
    bot.edit_message_text(
        "⌁︙ أرسل المدة الزمنية بين كل منشور وآخر بـ **الثواني** (الحد الأدنى 5 ثواني):",
        call.message.chat.id,
        call.message.message_id,
        reply_markup=markup,
        parse_mode="Markdown"
    )
    bot.register_next_step_handler_by_chat_id(call.message.chat.id, process_autopost_interval)

def process_autopost_interval(message):
    chat_id = str(message.chat.id)
    
    if not message.text or not message.text.strip().isdigit():
        bot.send_message(message.chat.id, "❌ يجب إدخال رقم صحيح يمثل الثواني.", reply_markup=autopost_settings_menu(message.chat.id)[1])
        return
        
    try:
        seconds = int(message.text.strip())
        
        if seconds < 5: 
            bot.send_message(message.chat.id, "❌ يجب إدخال رقم صحيح يمثل الثواني (الحد الأدنى 5 ثواني).", reply_markup=autopost_settings_menu(message.chat.id)[1])
            return
            
        load_autopost_settings()
        settings = AUTOPOST_SETTINGS.setdefault(chat_id, {"enabled": False, "interval": 3600, "mode": "random", "specific_index": 0, "phrases": [], "target_groups": []})

        settings["interval"] = seconds
        save_autopost_settings()

        bot.send_message(message.chat.id, f"✅ تم حفظ وقت التكرار ({seconds} ثانية) بنجاح.", reply_markup=autopost_settings_menu(message.chat.id)[1])
    
    except ValueError:
        bot.send_message(message.chat.id, "❌ حدث خطأ غير متوقع. الرجاء المحاولة مرة أخرى.", reply_markup=autopost_settings_menu(message.chat.id)[1])

@bot.callback_query_handler(func=lambda call: call.data in ["start_autopost", "stop_autopost"])
def toggle_autopost(call):
    chat_id = str(call.message.chat.id)
    load_autopost_settings()
    
    settings = AUTOPOST_SETTINGS.setdefault(chat_id, {"enabled": False, "interval": 3600, "mode": "random", "specific_index": 0, "phrases": [], "target_groups": []})

    if call.data == "start_autopost":
        if not settings.get("phrases"):
            bot.answer_callback_query(call.id, "⚠️ يجب إضافة كلايش (نصوص) قبل بدء النشر.", show_alert=True)
            return
        if not settings.get("target_groups"):
            bot.answer_callback_query(call.id, "⚠️ يجب إضافة مجموعات مستهدفة قبل بدء النشر.", show_alert=True)
            return

        settings["enabled"] = True
        save_autopost_settings()
        
        if chat_id not in AUTOPOST_THREADS or not AUTOPOST_THREADS[chat_id].is_alive():
            thread = threading.Thread(target=auto_post_scheduler, args=(int(chat_id), ), daemon=True)
            thread.start()
            AUTOPOST_THREADS[chat_id] = thread
            
        bot.answer_callback_query(call.id, "✅ تم بدء النشر التلقائي!")
    
    elif call.data == "stop_autopost":
        settings["enabled"] = False
        save_autopost_settings()
        bot.answer_callback_query(call.id, "❌ تم إيقاف النشر التلقائي!")

    bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=main_menu(int(chat_id)))

async def async_send_autopost(session_string, message_text, target_groups):
    try:
        client = TelegramClient(StringSession(session_string), API_ID, API_HASH)
        await client.connect()
        if not await client.is_user_authorized():
            await client.disconnect()
            return 0, "غير مفعّل"

        user = await client.get_me()
        success_count = 0
        
        for group_identifier in target_groups:
            try:
                entity = await client.get_entity(group_identifier)
                
                if getattr(entity, 'megagroup', False) or getattr(entity, 'channel', False):
                    await client.send_message(entity, message_text, parse_mode='html') 
                    success_count += 1
                    await asyncio.sleep(1) # تأخير لتجنب Rate Limit
            except FloodWaitError as fwe:
                 await asyncio.sleep(fwe.seconds + 5)
            except Exception:
                pass

        await client.disconnect()
        return success_count, f"@{user.username or user.first_name}"

    except Exception as e:
        print(f"⌁︙خطأ في النشر التلقائي لجلسة: {e}")
        return 0, f"خطأ ({type(e).__name__})"

def get_next_message(chat_id_str):
    load_autopost_settings()
    settings = AUTOPOST_SETTINGS[chat_id_str]
    phrases = settings["phrases"]
    mode = settings["mode"]
    
    if not phrases:
        return None
        
    if mode == "random":
        return random.choice(phrases)
    
    elif mode == "specific":
        current_index = settings.get("specific_index", 0)
        message = phrases[current_index]
        next_index = (current_index + 1) % len(phrases)
        settings["specific_index"] = next_index
        save_autopost_settings()
        
        return message

def auto_post_scheduler(chat_id):
    chat_id_str = str(chat_id)
    
    while True:
        load_autopost_settings()
        settings = AUTOPOST_SETTINGS.get(chat_id_str)
        if not settings or not settings.get("enabled", False):
            break

        sessions = load_sessions()
        user_sessions = [s for s in sessions if str(s.get("user_id")) == chat_id_str]
        
        if not user_sessions:
            settings["enabled"] = False
            save_autopost_settings()
            try:
                 bot.send_message(chat_id, "❌ النشر التلقائي مُفعّل لكن لا توجد جلسات. تم الإيقاف.")
            except: pass
            break

        if not settings.get("target_groups"):
            settings["enabled"] = False
            save_autopost_settings()
            try:
                 bot.send_message(chat_id, "❌ النشر التلقائي مُفعّل لكن لا توجد مجموعات مستهدفة. تم الإيقاف.")
            except: pass
            break
            
        message_text = get_next_message(chat_id_str)
        interval = settings.get("interval", 3600)
        
        if message_text is None:
            time.sleep(interval)
            continue
            
        total_success = 0
        for sess in user_sessions:
            try:
                success_count, acc_info = asyncio.run(async_send_autopost(sess["session"], message_text, settings["target_groups"]))
                total_success += success_count
            except Exception as e:
                print(f"⌁︙خطأ في النشر للجلسة: {e}")

        time.sleep(interval)

@bot.callback_query_handler(func=lambda call: call.data == "create_groups")
def handle_groups_main_menu(call):
    chat_id = call.message.chat.id
    markup = InlineKeyboardMarkup()
    is_creating = GROUP_CREATION_FLAGS.get(chat_id, False)
    
    text = "⌁︙اضغط على بدء لإنشاء مجموعات جديدة:"
    if is_creating:
        markup.add(InlineKeyboardButton("❌ إيقاف الإنشاء", callback_data="stop_creation"))
        text = "⌁︙جاري إنشاء المجموعات. اضغط على إيقاف لإنهاء العملية."
    else:
        markup.add(InlineKeyboardButton("▶️ بدء إنشاء مجموعات", callback_data="start_group_creation_legacy")) 
        
    markup.add(InlineKeyboardButton("‹ رجوع ›", callback_data="back"))
    
    bot.edit_message_text(text, chat_id, call.message.message_id, reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == "start_group_creation_legacy")
def handle_start_creation(call):
    sessions = load_sessions()
    user_sessions = [s for s in sessions if s.get("user_id") == call.from_user.id]

    if not user_sessions:
        bot.answer_callback_query(call.id, "⌁︙لا توجد جلسات مُضافة. أضف حساب أولاً.", show_alert=True)
        handle_groups_main_menu(call)
        return

    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("‹ رجوع ›", callback_data="create_groups"))
    bot.edit_message_text("⌁︙أرسل عدد المجموعات المطلوب إنشائها (رقم بين 1 و 100):", call.message.chat.id, call.message.message_id, reply_markup=markup)
    bot.register_next_step_handler_by_chat_id(call.message.chat.id, process_group_count)

def process_group_count(message):
    chat_id = message.chat.id
    
    if not message.text or not message.text.strip().isdigit():
        bot.send_message(chat_id, "❌ الرجاء إرسال رقم صحيح.", reply_markup=InlineKeyboardMarkup().add(InlineKeyboardButton("‹ رجوع ›", callback_data="create_groups")))
        return
        
    try:
        count = int(message.text.strip())
        if count <= 0 or count > 100:
            raise ValueError

        sessions = load_sessions()
        user_sessions = [s for s in sessions if s.get("user_id") == chat_id]
        
        GROUP_CREATION_FLAGS[chat_id] = True
        
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton("❌ إيقاف الإنشاء", callback_data="stop_creation"))
        markup.add(InlineKeyboardButton("‹ رجوع ›", callback_data="back"))

        bot.send_message(chat_id, f"⌁︙بدء إنشاء **{count}** مجموعة لكل جلسة...", reply_markup=markup, parse_mode="Markdown")

        for session in user_sessions:
            def run_create_groups(s, c, num):
                asyncio.run(async_create_groups(s["session"], c, num))
            threading.Thread(target=run_create_groups, args=(session, chat_id, count)).start()
            
    except ValueError:
        bot.send_message(chat_id, "❌ الرجاء إرسال رقم صحيح بين 1 و 100.", reply_markup=InlineKeyboardMarkup().add(InlineKeyboardButton("‹ رجوع ›", callback_data="create_groups")))

@bot.callback_query_handler(func=lambda call: call.data == "stop_creation")
def handle_stop_creation(call):
    chat_id = call.message.chat.id
    GROUP_CREATION_FLAGS[chat_id] = False 

    bot.answer_callback_query(call.id, "⌁︙سيتم إيقاف الإنشاء بعد الانتهاء من المجموعة الحالية.")
    
    handle_groups_main_menu(call)

async def async_create_groups(session_string, chat_id, count):
    try:
        client = TelegramClient(StringSession(session_string), API_ID, API_HASH)
        await client.connect()
        if not await client.is_user_authorized():
            await client.disconnect()
            bot.send_message(chat_id, "⌁︙الجلسة غير مفعّلة في مهمة الإنشاء.")
            GROUP_CREATION_FLAGS[chat_id] = False
            return

        user_acc = await client.get_me()
        user_name = user_acc.first_name or "حساب"
        
        today = datetime.now().strftime("%d-%m-%Y")
        description = "‹ تم الصنع بواسطة سورس هورس @H_0RSE›"
        
        for i in range(count):
            if not GROUP_CREATION_FLAGS.get(chat_id, False):
                bot.send_message(chat_id, f"⌁︙تم إيقاف عملية إنشاء المجموعات بواسطة المستخدم.")
                break

            title = f"{today} - {user_name} - {i+1}"
            
            result = await client(functions.channels.CreateChannelRequest(
                title=title,
                about=description,
                megagroup=True
            ))
            
            group = result.chats[0]
            for _ in range(3):
                try:
                    await client.send_message(group.id, description)
                except Exception:
                    pass
            
            invite = await client(functions.messages.ExportChatInviteRequest(group.id))
            
            bot.send_message(
                chat_id,
                f"⌁︙تم إنشاء المجموعة رقم {i+1}/{count} بواسطة {user_name} — [رابط الدعوة]({invite.link})",
                parse_mode="Markdown"
            )
            time.sleep(1) 

        await client.disconnect()
        
        if GROUP_CREATION_FLAGS.get(chat_id, False):
            bot.send_message(chat_id, f"✅ تم الانتهاء من إنشاء {count} مجموعة بنجاح للحساب {user_name}.", reply_markup=main_menu(chat_id))
            
        GROUP_CREATION_FLAGS[chat_id] = False 
    except Exception as e:
        GROUP_CREATION_FLAGS[chat_id] = False
        user_name = locals().get('user_name', 'الحساب') # في حال فشل الاتصال بالعميل
        bot.send_message(chat_id, f"خطأ أثناء إنشاء المجموعات للحساب {user_name}: {str(e)}", reply_markup=main_menu(chat_id))
def autoreply_menu(chat_id):
    load_autoreply_settings()
    settings = AUTOREPLY_SETTINGS.setdefault(str(chat_id), {"enabled": False, "welcome_messages": ["مرحباً بك في الحساب، اترك رسالتك وانتظر الرد."]})
    
    status = settings.get("enabled", False)
    messages = settings.get("welcome_messages", [])
    
    status_text = "✅ مُفعّل" if status else "❌ مُوقف"
    
    text = f"⌁︙ **إعدادات الرد التلقائي (عبر الجلسات):**\n\n"
    text += f"• **الحالة:** **{status_text}**\n"
    text += f"• **رسائل الترحيب ({len(messages)}):**\n"
    
    for i, msg in enumerate(messages):
        text += f"*{i+1}.* {msg[:50]}...\n"
        
    markup = InlineKeyboardMarkup()
    
    markup.add(InlineKeyboardButton("📝 تعيين رسالة/رسائل الترحيب", callback_data="set_welcome_message"))
    
    if status:
        markup.add(InlineKeyboardButton("❌ إيقاف الترحيب", callback_data="toggle_autoreply_off"))
    else:
        markup.add(InlineKeyboardButton("▶️ تشغيل الترحيب", callback_data="toggle_autoreply_on"))
        
    markup.add(InlineKeyboardButton("‹ رجوع ›", callback_data="back"))
    
    return text, markup

@bot.callback_query_handler(func=lambda call: call.data == "autoreply_menu")
def handle_autoreply_menu(call):
    text, markup = autoreply_menu(call.message.chat.id)
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode="Markdown")

@bot.callback_query_handler(func=lambda call: call.data == "set_welcome_message")
def request_welcome_message(call):
    markup = InlineKeyboardMarkup().add(InlineKeyboardButton("‹ إلغاء ›", callback_data="autoreply_menu"))
    prompt = "📝 **أرسل رسالة الترحيب الآن.**\n\n"
    prompt += "• **لإرسال عدة رسائل متتالية:** افصل بين كل رسالة والأخرى بالرمز **`|`**\n"
    prompt += "**مثال:** `سلام عليكم | أهلاً بك | اترك رسالتك وانتظر الرد.`"
    
    bot.edit_message_text(prompt, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode="Markdown")
    bot.register_next_step_handler_by_chat_id(call.message.chat.id, process_welcome_message)

def process_welcome_message(message):
    chat_id = str(message.chat.id)
    
    if not message.text:
         bot.send_message(message.chat.id, "❌ يجب إرسال **نص** الرسالة.", reply_markup=autoreply_menu(message.chat.id)[1])
         return
         
    # تقسيم الرسالة باستخدام الفاصل '|' وإزالة المسافات البيضاء من البداية والنهاية لكل رسالة
    new_messages = [msg.strip() for msg in message.text.split('|') if msg.strip()]

    if not new_messages:
         bot.send_message(message.chat.id, "❌ يجب أن تحتوي رسالتك على محتوى نصي.", reply_markup=autoreply_menu(message.chat.id)[1])
         return

    load_autoreply_settings()
    settings = AUTOREPLY_SETTINGS.setdefault(chat_id, {"enabled": False, "welcome_messages": ["مرحباً بك في الحساب، اترك رسالتك وانتظر الرد."]})

    settings["welcome_messages"] = new_messages
    save_autoreply_settings()

    bot.send_message(message.chat.id, f"✅ تم تعيين **{len(new_messages)}** رسالة ترحيب بنجاح.", reply_markup=autoreply_menu(message.chat.id)[1], parse_mode="Markdown")

@bot.callback_query_handler(func=lambda call: call.data in ["toggle_autoreply_on", "toggle_autoreply_off"])
def toggle_autoreply(call):
    chat_id = str(call.message.chat.id)
    
    load_autoreply_settings()
    settings = AUTOREPLY_SETTINGS.setdefault(chat_id, {"enabled": False, "welcome_messages": ["مرحباً بك في الحساب، اترك رسالتك وانتظر الرد."]})
    
    if call.data == "toggle_autoreply_on":
        if not settings.get("welcome_messages"):
            bot.answer_callback_query(call.id, "⚠️ يجب تعيين رسالة ترحيب أولاً.", show_alert=True)
            return
            
        sessions = load_sessions()
        user_sessions = [s for s in sessions if str(s.get("user_id")) == chat_id]
        if not user_sessions:
            bot.answer_callback_query(call.id, "⚠️ يجب إضافة حساب (جلسة) أولاً لتمكين الرد التلقائي.", show_alert=True)
            return
            
        settings["enabled"] = True
        save_autoreply_settings()
        if chat_id not in AUTOREPLY_MONITORS or not AUTOREPLY_MONITORS[chat_id].is_alive():
            thread = threading.Thread(target=start_autoreply_monitoring, args=(int(chat_id), ), daemon=True)
            thread.start()
            AUTOREPLY_MONITORS[chat_id] = thread
        
        bot.answer_callback_query(call.id, "✅ تم تشغيل الرد التلقائي وبدء مراقبة الحسابات!")
        
    else:
        settings["enabled"] = False
        save_autoreply_settings()
        
        # 2. إرسال إشارة إيقاف إلى ثريد المراقبة (بالتحديث في الإعدادات)
        bot.answer_callback_query(call.id, "❌ تم إيقاف الرد التلقائي. سيتم إيقاف المراقبة قريباً.")

    # تحديث القائمة
    text, markup = autoreply_menu(int(chat_id))
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode="Markdown")

def start_autoreply_monitoring(chat_id):
    """
    تدير عملية بدء المراقبة لجميع الجلسات الخاصة بالمستخدم المحدد.
    """
    chat_id_str = str(chat_id)
    
    load_autoreply_settings()
    settings = AUTOREPLY_SETTINGS.get(chat_id_str)
    
    if not settings or not settings.get("enabled", False):
        return

    sessions = load_sessions()
    user_sessions = [s for s in sessions if str(s.get("user_id")) == chat_id_str]
    
    if not user_sessions:        
        settings["enabled"] = False
        save_autoreply_settings()
        try: safe_send_message(chat_id, "❌ الرد التلقائي مُفعّل لكن لا توجد جلسات مُضافة. تم الإيقاف.")
        except: pass
        return

    # مهمة مراقبة لـ Telethon
    async def monitor_session(session_string, welcome_messages):
        client = None
        try:
            client = TelegramClient(StringSession(session_string), API_ID, API_HASH)
            await client.connect()
            if not await client.is_user_authorized():
                await client.disconnect()
                return
            
            self_id = (await client.get_me()).id
            user_info = (await client.get_me()).username or (await client.get_me()).first_name
            
            safe_send_message(chat_id, f"🔗 **بدء مراقبة الرد التلقائي للحساب:** @{user_info}", parse_mode="Markdown")

            @client.on(events.NewMessage(incoming=True, private=True))
            async def incoming_private_message_handler(event):
                load_autoreply_settings()
                current_settings = AUTOREPLY_SETTINGS.get(chat_id_str)
                if not current_settings or not current_settings.get("enabled", False):
                    raise Exception("Monitoring stopped by user.")
                if event.sender_id != self_id and not event.sender.bot:
                    for msg in welcome_messages:
                        try:                          
                            await event.reply(msg, parse_mode='html')
                            await asyncio.sleep(1) 
                        except FloodWaitError as fwe:
                            safe_send_message(
                                chat_id, 
                                f"⚠️ **تنبيه FloodWait:** إيقاف الرد الآلي للحساب @{user_info} مؤقتاً. انتظر {fwe.seconds} ثانية.", 
                                parse_mode="Markdown"
                            )
                            await asyncio.sleep(fwe.seconds + 5)
                            return
                        except Exception:
                        
                            pass
                    
                    # 💡 تنبيه للمالك بالرسالة التي جاءت
                    try:
                        sender_name = event.sender.username or event.sender.first_name
                        alert_text = f"🔔 **رد آلي تم إرساله من:** @{user_info}\n"
                        alert_text += f"• **المرسل:** @{sender_name}\n"
                        alert_text += f"• **رسالته:** {event.raw_text or 'وسائط'}"
                        safe_send_message(chat_id, alert_text, parse_mode="Markdown")
                    except Exception:
                        pass
            await client.run_until_disconnected() 

        except Exception as e:
            if "Monitoring stopped by user." not in str(e):
                 safe_send_message(chat_id, f"❌ **توقف الرد الآلي للحساب:** @{user_info} بسبب خطأ: {type(e).__name__}", parse_mode="Markdown")
            pass
        finally:
            if client and client.is_connected():
                await client.disconnect()
    monitoring_tasks = []
    
    for sess in user_sessions:
        if settings.get("enabled", False):
            messages = settings.get("welcome_messages", [])
            
            monitoring_tasks.append(monitor_session(sess["session"], messages))
    
    if monitoring_tasks:
        try:
             asyncio.run(asyncio.gather(*monitoring_tasks, return_exceptions=True))
        except RuntimeError:
             pass
        except Exception as e:
            safe_send_message(chat_id, f"❌ **خطأ عام في تجميع مهام المراقبة:** {str(e)}", parse_mode="Markdown")
    load_autoreply_settings()
    if AUTOREPLY_SETTINGS.get(chat_id_str, {}).get("enabled", False):
        AUTOREPLY_SETTINGS[chat_id_str]["enabled"] = False
        save_autoreply_settings()
        try: safe_send_message(chat_id, "❌ توقف الرد التلقائي لجميع الحسابات.", reply_markup=autoreply_menu(chat_id)[1])
        except: pass

def check_and_notify_expiration():
    time.sleep(30) 
    
    while True:
        time.sleep(180) 
        
        vip_users = load_vip_users()
        current_time = datetime.now()
        
        for user_id_str, expiry_date_str in list(vip_users.items()):
            user_id = int(user_id_str)            
            
            if expiry_date_str in ["lifetime", "not_vip_yet"] or user_id == ADMIN_ID:
                continue
                
            try:
                expiry_date = datetime.strptime(expiry_date_str, "%Y-%m-%d %H:%M:%S")
                if expiry_date < current_time:
                    try:
                        bot.send_message(
                            user_id,
                            "🔔 **تنبيه انتهاء الصلاحية!**\nانتهت صلاحية الفترة المجانية/التجريبية.\n**للاشتراك:** راسل المطور @f_r_3_a_o_n",
                            parse_mode="Markdown"
                        )
                    except telebot.apihelper.ApiTelegramException:
                        pass 
                    except Exception:
                        pass
                    
            except ValueError:
                vip_users[user_id_str] = "not_vip_yet"
                
        save_vip_users(vip_users)

if __name__ == '__main__':
    load_autopost_settings() 
    load_autoreply_settings() 

    threading.Thread(target=check_and_notify_expiration, daemon=True).start()
    
    print("⌁︙تم بدء تشغيل البوت.")
    bot.polling(none_stop=True)
