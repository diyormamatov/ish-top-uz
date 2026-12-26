import asyncio
from datetime import date, timedelta
import os
import random
import re

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")
import django
django.setup()

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import KeyboardButton, Message, ReplyKeyboardMarkup
from asgiref.sync import sync_to_async
from django.utils import timezone

from jobs.models import Job, PhoneOTP, Region, User

BOT_TOKEN = "9157186298:AAFTnH_WOAMLryCKVdd8p7ymGp7eVSPfhrQ"
dp = Dispatcher()


class RegState(StatesGroup):
    role = State()
    employer_type = State()
    full_name = State()
    phone = State()
    sms_code = State()
    password = State()


class AddJobState(StatesGroup):
    job_type = State()
    needed_date = State()
    title = State()
    price = State()
    phone = State()
    description = State()


def norm_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", raw or "")
    if digits.startswith("998") and len(digits) == 12:
        return f"+{digits}"
    if len(digits) == 9:
        return f"+998{digits}"
    return raw.strip()


@sync_to_async
def get_user_by_tg(tg_id: int):
    # Oddiy MVP uchun tg_id ni telefon yoki alohida maydonga bog'lash mumkin; hozir login/parol yoki oxirgi tasdiqlangan foydalanuvchi o'rniga ro'yxatdan o'tish oqimi bor.
    return None


@sync_to_async
def create_otp_and_user(phone, full_name, role, employer_type):
    role_val = User.Role.EMPLOYER if role == "employer" else User.Role.SEEKER
    emp_val = employer_type if employer_type in dict(User.EmployerType.choices) else User.EmployerType.INDIVIDUAL
    user, _ = User.objects.get_or_create(phone=phone)
    user.full_name = full_name
    user.role = role_val
    user.employer_type = emp_val
    user.save()

    code = f"{random.randint(100000, 999999)}"
    PhoneOTP.objects.filter(phone=phone, is_used=False).update(is_used=True)
    PhoneOTP.create_code(phone=phone, code=code)
    print(f"[BOT SMS KOD] {phone} -> {code}")
    return code


@sync_to_async
def verify_otp_and_set_password(phone, code, password):
    otp = PhoneOTP.objects.filter(phone=phone, code=code, is_used=False).order_by("-created_at").first()
    if not otp or not otp.is_valid():
        return False, "Kod noto'g'ri yoki muddati o'tgan."
    otp.is_used = True
    otp.save(update_fields=["is_used"])
    user = User.objects.filter(phone=phone).first()
    if not user:
        return False, "Foydalanuvchi topilmadi."
    user.is_phone_verified = True
    user.set_password(password)
    user.save()
    return True, user


@sync_to_async
def get_jobs_by_type(job_type):
    qs = Job.objects.select_related("owner", "region").filter(status=Job.Status.OPEN)
    if job_type in (Job.JobType.DAILY, Job.JobType.PERMANENT):
        qs = qs.filter(job_type=job_type)
    return list(qs.order_by("-created_at")[:5])


@sync_to_async
def create_job_from_bot(owner_phone, job_type, needed_date, title, price_text, phone, description):
    owner = User.objects.filter(phone=owner_phone, is_phone_verified=True).first()
    if not owner:
        return None, "Avval /royxat dan o'tib telefonni tasdiqlang."
    if owner.role != User.Role.EMPLOYER and not owner.is_staff:
        return None, "Faqat ish beruvchi akkaunti e'lon yuklay oladi."
    region = Region.objects.first()
    job = Job.objects.create(
        owner=owner,
        title=title,
        job_type=job_type,
        needed_date=needed_date if job_type == Job.JobType.DAILY else None,
        region=region,
        price_text=price_text,
        phone=phone,
        description=description,
    )
    return job, None


main_kb = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="Kundalik ishlar"), KeyboardButton(text="Doimiy ishlar")],
        [KeyboardButton(text="Ish yuklash"), KeyboardButton(text="Ro'yxatdan o'tish")],
    ],
    resize_keyboard=True,
)


@dp.message(CommandStart())
async def start_cmd(message: Message):
    await message.answer(
        "IshTop UZ botiga xush kelibsiz!\n"
        "Kundalik va doimiy ishlarni ko'ring yoki ish beruvchi sifatida e'lon yuklang.",
        reply_markup=main_kb,
    )


@dp.message(F.text == "Kundalik ishlar")
async def list_daily(message: Message):
    jobs = await get_jobs_by_type(Job.JobType.DAILY)
    if not jobs:
        await message.answer("Hozircha ochiq kundalik ishlar yo'q.")
        return
    txt = "\n\n".join(
        f"🟡 {j.title} ({j.owner.get_employer_type_display()})\n📅 Sana: {j.needed_date}\n💰 {j.price_text}\n📞 {j.phone}"
        for j in jobs
    )
    await message.answer(txt)


@dp.message(F.text == "Doimiy ishlar")
async def list_permanent(message: Message):
    jobs = await get_jobs_by_type(Job.JobType.PERMANENT)
    if not jobs:
        await message.answer("Hozircha ochiq doimiy ishlar yo'q.")
        return
    txt = "\n\n".join(
        f"🔵 {j.title} ({j.owner.get_employer_type_display()})\n💰 {j.price_text}\n📞 {j.phone}"
        for j in jobs
    )
    await message.answer(txt)


@dp.message(F.text == "Ro'yxatdan o'tish")
async def reg_start(message: Message, state: FSMContext):
    kb = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="Ish beruvchi"), KeyboardButton(text="Ish qidiruvchi")]],
        resize_keyboard=True,
    )
    await state.set_state(RegState.role)
    await message.answer("Kim sifatida ro'yxatdan o'tasiz?", reply_markup=kb)


@dp.message(RegState.role)
async def reg_role(message: Message, state: FSMContext):
    role = "employer" if "beruvchi" in (message.text or "").lower() else "seeker"
    await state.update_data(role=role)
    if role == "employer":
        kb = ReplyKeyboardMarkup(
            keyboard=[
                [KeyboardButton(text="Korxona / Tashkilot"), KeyboardButton(text="Tadbirkor / Do'kon / Usta")],
                [KeyboardButton(text="Jismoniy shaxs"), KeyboardButton(text="Boshqa")],
            ],
            resize_keyboard=True,
        )
        await state.set_state(RegState.employer_type)
        await message.answer("Ish beruvchi kategoriyasini tanlang:", reply_markup=kb)
    else:
        await state.update_data(employer_type=User.EmployerType.INDIVIDUAL)
        await state.set_state(RegState.full_name)
        await message.answer("Ism-familiyangizni yozing:", reply_markup=main_kb)


@dp.message(RegState.employer_type)
async def reg_emp_type(message: Message, state: FSMContext):
    txt = (message.text or "").lower()
    mapping = {
        "korxona": User.EmployerType.COMPANY,
        "tadbirkor": User.EmployerType.BUSINESS,
        "jismoniy": User.EmployerType.INDIVIDUAL,
    }
    emp_type = next((v for k, v in mapping.items() if k in txt), User.EmployerType.OTHER)
    await state.update_data(employer_type=emp_type)
    await state.set_state(RegState.full_name)
    await message.answer("Ism-familiyangizni yozing:", reply_markup=main_kb)


@dp.message(RegState.full_name)
async def reg_name(message: Message, state: FSMContext):
    await state.update_data(full_name=message.text.strip())
    await state.set_state(RegState.phone)
    await message.answer("Telefon raqamingizni kiriting (+998901234567):")


@dp.message(RegState.phone)
async def reg_phone(message: Message, state: FSMContext):
    phone = norm_phone(message.text)
    data = await state.get_data()
    await create_otp_and_user(phone, data["full_name"], data["role"], data["employer_type"])
    await state.update_data(phone=phone)
    await state.set_state(RegState.sms_code)
    await message.answer("SMS kod yuborildi (lokalda terminalga chiqdi). 6 xonali kodni kiriting:")


@dp.message(RegState.sms_code)
async def reg_sms(message: Message, state: FSMContext):
    await state.update_data(sms_code=message.text.strip())
    await state.set_state(RegState.password)
    await message.answer("Endi akkauntingiz uchun parol o'rnating (kamida 6 belgi):")


@dp.message(RegState.password)
async def reg_pass(message: Message, state: FSMContext):
    data = await state.get_data()
    ok, res = await verify_otp_and_set_password(data["phone"], data["sms_code"], message.text.strip())
    await state.clear()
    if not ok:
        await message.answer(f"❌ {res}", reply_markup=main_kb)
        return
    await state.update_data(logged_phone=data["phone"])
    await message.answer(f"✅ Tasdiqlandi! Login: {data['phone']}", reply_markup=main_kb)


@dp.message(F.text == "Ish yuklash")
async def add_job_start(message: Message, state: FSMContext):
    data = await state.get_data()
    if not data.get("logged_phone"):
        await message.answer("Avval 'Ro'yxatdan o'tish' orqali telefonni tasdiqlang.", reply_markup=main_kb)
        return
    kb = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="Kundalik"), KeyboardButton(text="Doimiy")]],
        resize_keyboard=True,
    )
    await state.set_state(AddJobState.job_type)
    await message.answer("Ish turini tanlang:", reply_markup=kb)


@dp.message(AddJobState.job_type)
async def add_job_type(message: Message, state: FSMContext):
    job_type = Job.JobType.PERMANENT if "doimiy" in (message.text or "").lower() else Job.JobType.DAILY
    await state.update_data(job_type=job_type)
    if job_type == Job.JobType.DAILY:
        today = timezone.localdate()
        max_d = today + timedelta(days=4)
        await state.set_state(AddJobState.needed_date)
        await message.answer(f"Qachonga kerak? YYYY-MM-DD formatda ({today} .. {max_d}):", reply_markup=main_kb)
    else:
        await state.update_data(needed_date=None)
        await state.set_state(AddJobState.title)
        await message.answer("Ish nomini yozing:", reply_markup=main_kb)


@dp.message(AddJobState.needed_date)
async def add_job_date(message: Message, state: FSMContext):
    today = timezone.localdate()
    max_d = today + timedelta(days=4)
    try:
        d = date.fromisoformat(message.text.strip())
    except ValueError:
        await message.answer("Sana formati noto'g'ri. Masalan: 2026-12-28")
        return
    if d < today or d > max_d:
        await message.answer(f"Faqat {today} dan {max_d} gacha bo'lgan sanani kiriting.")
        return
    await state.update_data(needed_date=d)
    await state.set_state(AddJobState.title)
    await message.answer("Ish nomini yozing:")


@dp.message(AddJobState.title)
async def add_job_title(message: Message, state: FSMContext):
    await state.update_data(title=message.text.strip())
    await state.set_state(AddJobState.price)
    await message.answer("Haq / maoshni yozing:")


@dp.message(AddJobState.price)
async def add_job_price(message: Message, state: FSMContext):
    await state.update_data(price=message.text.strip())
    await state.set_state(AddJobState.phone)
    await message.answer("Bog'lanish telefon raqamini yozing:")


@dp.message(AddJobState.phone)
async def add_job_phone(message: Message, state: FSMContext):
    await state.update_data(phone=norm_phone(message.text))
    await state.set_state(AddJobState.description)
    await message.answer("Qisqacha tavsif yozing:")


@dp.message(AddJobState.description)
async def add_job_desc(message: Message, state: FSMContext):
    data = await state.get_data()
    job, err = await create_job_from_bot(
        owner_phone=data.get("logged_phone"),
        job_type=data["job_type"],
        needed_date=data.get("needed_date"),
        title=data["title"],
        price_text=data["price"],
        phone=data["phone"],
        description=message.text.strip(),
    )
    # logged_phone ni saqlab qolish uchun boshqa kalitlarni tozalash
    logged = data.get("logged_phone")
    await state.clear()
    if logged:
        await state.update_data(logged_phone=logged)
    if err:
        await message.answer(f"❌ {err}", reply_markup=main_kb)
        return
    await message.answer(f"✅ Bazaga qo'shildi! #{job.id} — {job.title}", reply_markup=main_kb)


async def main():
    bot = Bot(token=BOT_TOKEN)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())