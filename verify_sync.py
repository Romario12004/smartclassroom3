import os, django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'smart_classroom.settings')
django.setup()

from accounts.models import Material, Subject

print("=== ALL MATERIALS ===")
for m in Material.objects.all():
    desc = m.description[:50] if m.description else ""
    has_pdf = bool(m.pdf_file)
    print(f"  [{m.source_type}] id={m.id} | {m.title} | subject={m.subject} | pdf={has_pdf} | lecture_id={m.web_lecture_id}")
    if desc:
        print(f"           desc: {desc}")

print(f"\nTotal materials: {Material.objects.count()}")
print(f"  Upload type: {Material.objects.filter(source_type='upload').count()}")
print(f"  Lecture type: {Material.objects.filter(source_type='lecture').count()}")

print("\n=== SUBJECTS WITH MATERIAL COUNTS ===")
for s in Subject.objects.all():
    total = s.materials.count()
    lectures = s.materials.filter(source_type='lecture').count()
    uploads = s.materials.filter(source_type='upload').count()
    print(f"  {s.name} (code={s.code}): {total} materials ({uploads} uploads, {lectures} lectures)")
