from django.core.management.base import BaseCommand
from jobs.models import Category, District, Region

UZ_REGIONS = {
    "Toshkent shahri": [
        "Bektemir", "Chilonzor", "Mirobod", "Mirzo Ulug'bek", "Olmazor",
        "Sergeli", "Shayxontohur", "Uchtepa", "Yakkasaroy", "Yangihayot",
        "Yashnobod", "Yunusobod",
    ],
    "Toshkent viloyati": [
        "Angren", "Bekobod", "Bo'ka", "Bo'stonliq", "Chinoz", "Chirchiq",
        "Ohangaron", "Oqqo'rg'on", "Parkent", "Piskent", "Qibray",
        "Quyi Chirchiq", "O'rta Chirchiq", "Yangiyo'l", "Yuqori Chirchiq", "Zangiota",
    ],
    "Andijon viloyati": [
        "Andijon shahri", "Asaka", "Baliqchi", "Bo'ston", "Buloqboshi",
        "Izboskan", "Marhamat", "Oltinko'l", "Paxtaobod", "Qo'rg'ontepa",
        "Shahrixon", "Ulug'nor", "Xo'jaobod",
    ],
    "Buxoro viloyati": [
        "Buxoro shahri", "Olot", "Buxoro", "G'ijduvon", "Jondor", "Kogon",
        "Peshku", "Qorako'l", "Qorovulbozor", "Romitan", "Shofirkon", "Vobkent",
    ],
    "Farg'ona viloyati": [
        "Farg'ona shahri", "Bag'dod", "Beshariq", "Buvayda", "Dang'ara",
        "Furqat", "Marg'ilon", "Oltiariq", "Qo'qon", "Qo'shtepa", "Quva",
        "Rishton", "So'x", "Toshloq", "Uchko'prik", "Yozyovon",
    ],
    "Jizzax viloyati": [
        "Jizzax shahri", "Arnasoy", "Baxmal", "Do'stlik", "Forish",
        "G'allaorol", "Mirzacho'l", "Paxtakor", "Yangiobod", "Zafarobod", "Zomin",
    ],
    "Xorazm viloyati": [
        "Urganch shahri", "Bog'ot", "Gurlan", "Xiva", "Xonqa",
        "Qo'shko'pir", "Shovot", "Urganch", "Yangiariq", "Yangibozor",
    ],
    "Namangan viloyati": [
        "Namangan shahri", "Chortoq", "Chust", "Kosonsoy", "Mingbuloq",
        "Namangan", "Norin", "Pop", "To'raqo'rg'on", "Uchqo'rg'on",
        "Uychi", "Yangiqo'rg'on",
    ],
    "Navoiy viloyati": [
        "Navoiy shahri", "Karmana", "Konimex", "Navbahor", "Nurota",
        "Qiziltepa", "Tomdi", "Uchquduq", "Zarafshon",
    ],
    "Qashqadaryo viloyati": [
        "Qarshi shahri", "Chiroqchi", "Dehqonobod", "G'uzor", "Kasbi",
        "Kitob", "Koson", "Mirishkor", "Muborak", "Nishon", "Qamashi",
        "Shahrisabz", "Yakkabog'",
    ],
    "Qoraqalpog'iston Respublikasi": [
        "Nukus shahri", "Amudaryo", "Beruniy", "Chimboy", "Ellikqal'a",
        "Kegeyli", "Mo'ynoq", "Nukus", "Qonliko'l", "Qo'ng'irot",
        "Qorao'zak", "Shumanay", "Taxtako'pir", "To'rtko'l", "Xo'jayli",
    ],
    "Samarqand viloyati": [
        "Samarqand shahri", "Bulung'ur", "Ishtixon", "Jomboy", "Kattaqo'rg'on",
        "Narpay", "Nurobod", "Oqdaryo", "Pastdarg'om", "Paxtachi",
        "Payariq", "Qo'shrabot", "Samarqand", "Toyloq", "Urgut",
    ],
    "Sirdaryo viloyati": [
        "Guliston shahri", "Boyovut", "Guliston", "Mirzaobod", "Oqoltin",
        "Sardoba", "Sayxunobod", "Sirdaryo", "Xovos",
    ],
    "Surxondaryo viloyati": [
        "Termiz shahri", "Angor", "Bandixon", "Boysun", "Denov",
        "Jarqo'rg'on", "Muzrabot", "Oltinsoy", "Qiziriq", "Qumqo'rg'on",
        "Sariosiyo", "Sherobod", "Sho'rchi", "Termiz", "Uzun",
    ],
}

CATEGORIES = [
    "Qurilish va ta'mirlash",
    "Santexnik / Elektrik",
    "Yuk tashish va haydovchi",
    "Kundalik yordamchi ishchi",
    "Sotuvchi / Kassir",
    "Oshpaz / Umumiy ovqatlanish",
    "Qishloq xo'jaligi",
    "Boshqa",
]


class Command(BaseCommand):
    help = "O'zbekiston viloyat, tuman va sohalarini bazaga yuklaydi"

    def handle(self, *args, **options):
        for region_name, districts in UZ_REGIONS.items():
            region, _ = Region.objects.get_or_create(name=region_name)
            for district_name in districts:
                District.objects.get_or_create(region=region, name=district_name)

        for cat_name in CATEGORIES:
            Category.objects.get_or_create(name=cat_name)

        self.stdout.write(self.style.SUCCESS("Hududlar va sohalar muvaffaqiyatli yuklandi!"))