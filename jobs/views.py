from datetime import date, timedelta
import random
import re
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.db.models import F, Q
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from .models import Category, District, Job, PhoneOTP, Region, User


def normalize_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", raw or "")
    if digits.startswith("998") and len(digits) == 12:
        return f"+{digits}"
    if len(digits) == 9:
        return f"+998{digits}"
    return raw.strip()


def send_sms_code(phone: str, code: str):
    # Lokal rejimda SMS terminalga chiqadi; serverda Eskiz/PlayMobile API ga ulanadi.
    print(f"[SMS KOD] {phone} -> {code} (5 daqiqa amal qiladi)")


def register_view(request):
    error = None
    if request.method == "POST":
        phone = normalize_phone(request.POST.get("phone", ""))
        full_name = request.POST.get("full_name", "").strip()
        role = request.POST.get("role", User.Role.SEEKER).strip()
        employer_type = request.POST.get("employer_type", User.EmployerType.INDIVIDUAL).strip()
        company_name = request.POST.get("company_name", "").strip()

        if not phone.startswith("+998") or len(phone) != 13:
            error = "Telefon raqamni +998901234567 formatida kiriting."
        elif User.objects.filter(phone=phone, is_phone_verified=True).exists():
            error = "Bu telefon raqam allaqachon ro'yxatdan o'tgan. Kirish sahifasidan kiring."
        else:
            role = role if role in (User.Role.EMPLOYER, User.Role.SEEKER) else User.Role.SEEKER
            employer_type = (
                employer_type
                if employer_type in dict(User.EmployerType.choices)
                else User.EmployerType.INDIVIDUAL
            )

            user, _ = User.objects.get_or_create(phone=phone)
            user.full_name = full_name
            user.role = role
            user.employer_type = employer_type
            user.company_name = company_name if role == User.Role.EMPLOYER else ""
            user.is_active = True
            user.save()

            code = f"{random.randint(100000, 999999)}"
            PhoneOTP.objects.filter(phone=phone, is_used=False).update(is_used=True)
            PhoneOTP.create_code(phone=phone, code=code)
            send_sms_code(phone, code)

            request.session["pending_phone"] = phone
            return redirect("verify_sms")

    return render(
        request,
        "jobs/register.html",
        {
            "error": error,
            "roles": User.Role.choices,
            "employer_types": User.EmployerType.choices,
        },
    )


def verify_sms_view(request):
    phone = request.session.get("pending_phone")
    if not phone:
        return redirect("register")

    error = None
    if request.method == "POST":
        code = request.POST.get("code", "").strip()
        otp = (
            PhoneOTP.objects.filter(phone=phone, code=code, is_used=False)
            .order_by("-created_at")
            .first()
        )
        if not otp or not otp.is_valid():
            error = "SMS kod noto'g'ri yoki muddati o'tgan."
        else:
            otp.is_used = True
            otp.save(update_fields=["is_used"])

            user = get_object_or_404(User, phone=phone)
            user.is_phone_verified = True
            user.save(update_fields=["is_phone_verified"])

            request.session["verified_phone_for_password"] = phone
            return redirect("set_password")

    return render(request, "jobs/verify_sms.html", {"phone": phone, "error": error})


def set_password_view(request):
    phone = request.session.get("verified_phone_for_password")
    if not phone:
        return redirect("register")

    error = None
    if request.method == "POST":
        password = request.POST.get("password", "")
        password2 = request.POST.get("password2", "")
        if len(password) < 6:
            error = "Parol kamida 6 ta belgidan iborat bo'lsin."
        elif password != password2:
            error = "Parollar bir xil emas."
        else:
            user = get_object_or_404(User, phone=phone)
            user.set_password(password)
            user.save()

            request.session.pop("pending_phone", None)
            request.session.pop("verified_phone_for_password", None)

            login(request, user)
            return redirect("job_list")

    return render(request, "jobs/set_password.html", {"phone": phone, "error": error})


def login_view(request):
    error = None
    if request.method == "POST":
        phone = normalize_phone(request.POST.get("phone", ""))
        password = request.POST.get("password", "")
        user = authenticate(request, username=phone, password=password)
        if not user:
            error = "Telefon raqam yoki parol noto'g'ri."
        elif not user.is_phone_verified:
            error = "Telefon raqam SMS orqali tasdiqlanmagan."
        else:
            login(request, user)
            return redirect("job_list")
    return render(request, "jobs/login.html", {"error": error})


@require_POST
def logout_view(request):
    logout(request)
    return redirect("job_list")

@login_required(login_url='/login/')
def job_list(request):
    jobs = Job.objects.select_related("owner", "region", "district", "category")

    job_type = request.GET.get("job_type", "").strip()
    employer_type = request.GET.get("employer_type", "").strip()
    region_id = request.GET.get("region", "").strip()
    district_id = request.GET.get("district", "").strip()
    category_id = request.GET.get("category", "").strip()
    status = request.GET.get("status", "open").strip()
    q = request.GET.get("q", "").strip()

    if job_type in (Job.JobType.DAILY, Job.JobType.PERMANENT):
        jobs = jobs.filter(job_type=job_type)
    if employer_type in dict(User.EmployerType.choices):
        jobs = jobs.filter(owner__employer_type=employer_type)
    if region_id.isdigit():
        jobs = jobs.filter(region_id=int(region_id))
    if district_id.isdigit():
        jobs = jobs.filter(district_id=int(district_id))
    if category_id.isdigit():
        jobs = jobs.filter(category_id=int(category_id))
    if status in (Job.Status.OPEN, Job.Status.CLOSED):
        jobs = jobs.filter(status=status)
    if q:
        jobs = jobs.filter(Q(title__icontains=q) | Q(description__icontains=q) | Q(owner__company_name__icontains=q))

    districts = (
        District.objects.filter(region_id=int(region_id))
        if region_id.isdigit()
        else District.objects.none()
    )

    return render(
        request,
        "jobs/job_list.html",
        {
            "jobs": jobs,
            "regions": Region.objects.all(),
            "districts": districts,
            "categories": Category.objects.all(),
            "employer_types": User.EmployerType.choices,
            "filters": {
                "job_type": job_type,
                "employer_type": employer_type,
                "region": region_id,
                "district": district_id,
                "category": category_id,
                "status": status,
                "q": q,
            },
        },
    )


@login_required
def job_create(request):
    if request.user.role != User.Role.EMPLOYER and not request.user.is_staff:
        return HttpResponseForbidden("Faqat ish beruvchi akkaunti e'lon yuklay oladi.")

    regions = Region.objects.all()
    categories = Category.objects.all()
    error = None
    today = timezone.localdate()
    max_daily_date = today + timedelta(days=4)

    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        job_type = request.POST.get("job_type", Job.JobType.DAILY).strip()
        region_id = request.POST.get("region", "").strip()
        district_id = request.POST.get("district", "").strip()
        category_id = request.POST.get("category", "").strip()
        needed_date_str = request.POST.get("needed_date", "").strip()
        price_text = request.POST.get("price_text", "").strip()
        description = request.POST.get("description", "").strip()
        phone = normalize_phone(request.POST.get("phone", "") or request.user.phone)

        needed_date = None
        if job_type == Job.JobType.DAILY:
            if not needed_date_str:
                error = "Kundalik ish uchun qachonga kerakligini (sana) kiriting."
            else:
                try:
                    needed_date = date.fromisoformat(needed_date_str)
                except ValueError:
                    error = "Sana formati noto'g'ri."
                else:
                    if needed_date < today:
                        error = "O'tgan sanaga kundalik ish yuklab bo'lmaydi."
                    elif needed_date > max_daily_date:
                        error = "Kundalik ishni eng ko'pi bilan 3-4 kun oldin (bugundan +4 kun) yuklash mumkin."

        if not error and not (title and region_id.isdigit() and price_text and phone):
            error = "Nom, viloyat, haq/maosh va telefon raqamni to'ldiring."

        if not error:
            region = get_object_or_404(Region, pk=int(region_id))
            district = (
                District.objects.filter(pk=int(district_id), region=region).first()
                if district_id.isdigit()
                else None
            )
            category = (
                Category.objects.filter(pk=int(category_id)).first()
                if category_id.isdigit()
                else None
            )

            Job.objects.create(
                owner=request.user,
                title=title,
                job_type=job_type if job_type in (Job.JobType.DAILY, Job.JobType.PERMANENT) else Job.JobType.DAILY,
                region=region,
                district=district,
                category=category,
                needed_date=needed_date if job_type == Job.JobType.DAILY else None,
                price_text=price_text,
                description=description,
                phone=phone,
            )
            return redirect("job_list")

    return render(
        request,
        "jobs/job_create.html",
        {
            "regions": regions,
            "categories": categories,
            "error": error,
            "today_iso": today.isoformat(),
            "max_daily_iso": max_daily_date.isoformat(),
        },
    )


@require_POST
def job_call_click(request, pk):
    job = get_object_or_404(Job, pk=pk)
    Job.objects.filter(pk=pk).update(call_clicks=F("call_clicks") + 1)
    job.refresh_from_db()
    return JsonResponse({"ok": True, "phone": job.phone, "call_clicks": job.call_clicks})


@login_required
@require_POST
def job_close(request, pk):
    job = get_object_or_404(Job, pk=pk)
    if job.owner_id != request.user.id and not request.user.is_staff:
        return HttpResponseForbidden("Bu e'lonni faqat uni yuklagan ish beruvchi yopa oladi.")
    job.status = Job.Status.CLOSED
    job.save(update_fields=["status"])
    return redirect("job_list")


def districts_by_region(request, region_id):
    items = list(District.objects.filter(region_id=region_id).values("id", "name"))
    return JsonResponse({"districts": items})
