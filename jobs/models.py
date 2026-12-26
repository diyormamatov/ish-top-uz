from datetime import timedelta
from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone


class UserManager(BaseUserManager):
    def create_user(self, phone, password=None, **extra_fields):
        if not phone:
            raise ValueError("Telefon raqam majburiy")
        phone = phone.strip()
        user = self.model(phone=phone, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, phone, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("is_phone_verified", True)
        extra_fields.setdefault("role", User.Role.EMPLOYER)
        return self.create_user(phone, password=password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    class Role(models.TextChoices):
        EMPLOYER = "employer", "Ish beruvchi"
        SEEKER = "seeker", "Ish qidiruvchi"

    class EmployerType(models.TextChoices):
        COMPANY = "company", "Korxona / Tashkilot"
        BUSINESS = "business", "Tadbirkor / Do'kon / Usta"
        INDIVIDUAL = "individual", "Jismoniy shaxs"
        OTHER = "other", "Boshqa"

    phone = models.CharField(max_length=20, unique=True)
    full_name = models.CharField(max_length=150, blank=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.SEEKER)
    employer_type = models.CharField(
        max_length=20,
        choices=EmployerType.choices,
        default=EmployerType.INDIVIDUAL,
    )
    company_name = models.CharField(max_length=180, blank=True)
    is_phone_verified = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = UserManager()

    USERNAME_FIELD = "phone"
    REQUIRED_FIELDS = []

    def __str__(self):
        return f"{self.phone} ({self.get_role_display()})"


class PhoneOTP(models.Model):
    phone = models.CharField(max_length=20, db_index=True)
    code = models.CharField(max_length=6)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    is_used = models.BooleanField(default=False)

    @classmethod
    def create_code(cls, phone, code):
        return cls.objects.create(
            phone=phone,
            code=code,
            expires_at=timezone.now() + timedelta(minutes=5),
        )

    def is_valid(self):
        return (not self.is_used) and (timezone.now() <= self.expires_at)


class Region(models.Model):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class District(models.Model):
    region = models.ForeignKey(Region, on_delete=models.CASCADE, related_name="districts")
    name = models.CharField(max_length=120)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["region", "name"], name="unique_district_per_region")
        ]

    def __str__(self):
        return f"{self.region.name} - {self.name}"


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Job(models.Model):
    class JobType(models.TextChoices):
        DAILY = "daily", "Kundalik / Vaqtinchalik"
        PERMANENT = "permanent", "Doimiy ish"

    class Status(models.TextChoices):
        OPEN = "open", "Ochiq"
        CLOSED = "closed", "Yopilgan"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="jobs",
    )
    title = models.CharField(max_length=200)
    job_type = models.CharField(max_length=20, choices=JobType.choices, default=JobType.DAILY)
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True)

    region = models.ForeignKey(Region, on_delete=models.CASCADE, related_name="jobs")
    district = models.ForeignKey(District, on_delete=models.SET_NULL, null=True, blank=True, related_name="jobs")

    needed_date = models.DateField(null=True, blank=True)  # Kundalik ish qachonga kerakligi
    price_text = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    phone = models.CharField(max_length=30)

    status = models.CharField(max_length=15, choices=Status.choices, default=Status.OPEN)
    call_clicks = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"[{self.get_job_type_display()}] {self.title}"