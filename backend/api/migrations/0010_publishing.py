from django.db import migrations, models


def publish_existing(apps, schema_editor):
    Poem = apps.get_model("api", "Poem")
    Gallery = apps.get_model("api", "GalleryItem")
    for poem in Poem.objects.iterator():
        if Gallery.objects.filter(poem=poem, item_type="poem").exists():
            continue
        Gallery.objects.create(
            poem=poem, item_type="poem",
            title=poem.title, content=poem.content, author=poem.author,
                          media_type=poem.media_type, media_file=poem.media_file.name or "",
                          published_date=poem.created_at,
        )


class Migration(migrations.Migration):
    dependencies = [("api", "0009_alter_comment_user_alter_like_user_and_more"),
                    migrations.swappable_dependency("auth.User")]
    operations = [
        migrations.AddField(model, "owner", models.ForeignKey(
            "auth.User", null=True, editable=False, on_delete=models.CASCADE))
        for model in ("poem", "galleryitem")
    ] + [
        migrations.AlterField("galleryitem", "author", models.CharField(
            max_length=150, blank=True, null=True)),
        migrations.RunPython(publish_existing, migrations.RunPython.noop),
    ]
