from django.contrib import admin
from django.utils.html import format_html
from django import forms
from .upload_policy import check_upload
from .models import Message, GalleryItem, UserProfile, Poem, Like, Comment

@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'subject', 'created_at')
    search_fields = ('name', 'email', 'subject', 'content')
    list_filter = ('created_at',)
    date_hierarchy = 'created_at'

class WorkForm(forms.ModelForm):
    def clean(self):
        data = super().clean()
        kind = data.get("media_type")
        upload = data.get("media_file")
        poem = data.get("poem")
        if poem and data.get("item_type") == "poem":
            for field in ("title", "author", "content", "media_type", "media_file"):
                data[field] = getattr(poem, field)
            return data
        if not data.get("title"):
            self.add_error("title", "Enter a title.")
        if kind == "text" and not (data.get("content") or data.get("description")):
            self.add_error("content", "Enter the text of the work.")
        if kind != "text" and not upload:
            self.add_error("media_file", "Choose a file.")
        elif upload and "media_file" in self.changed_data:
            try:
                check_upload(kind, upload)
            except ValueError as exc:
                self.add_error("media_file", str(exc))
        return data


@admin.register(Poem)
class PoemAdmin(admin.ModelAdmin):
    form = WorkForm


@admin.register(GalleryItem)
class GalleryItemAdmin(admin.ModelAdmin):
    form = WorkForm
    list_display = ('title', 'item_type', 'media_type', 'author', 'published_date', 'thumbnail_preview')
    list_filter = ('item_type', 'media_type', 'published_date')
    search_fields = ('title', 'description', 'author', 'publisher')
    date_hierarchy = 'published_date'
    readonly_fields = ('thumbnail_preview',)
    filter_horizontal = ()
    raw_id_fields = ('poem',)
    prepopulated_fields = {}
    fieldsets = (
        (None, {
            'fields': ('title', 'description', 'item_type', 'media_type')
        }),
        ('Media', {
            'fields': ('media_file', 'thumbnail', 'thumbnail_preview')
        }),
        ('Content', {
            'fields': ('content', 'poem')
        }),
        ('Publication Details', {
            'fields': ('author', 'published_date', 'publisher', 'publication_date', 'isbn'),
            'classes': ('collapse',)
        }),
    )
    
    def thumbnail_preview(self, obj):
        if obj and obj.thumbnail:
            return format_html('<img src="{}" style="max-height:100px;max-width:100px" />', obj.thumbnail.url)
        return "No thumbnail"
    thumbnail_preview.short_description = 'Thumbnail Preview'
    
    def get_fieldsets(self, request, obj=None):
        fieldsets = super().get_fieldsets(request, obj)
        # Only show thumbnail field for document media type
        if obj and obj.media_type != 'document':
            fieldsets = list(fieldsets)
            fieldsets[1] = ('Media', {'fields': ('media_file',)})
        return fieldsets

# Register other models if they're not already registered
if not admin.site.is_registered(UserProfile):
    admin.site.register(UserProfile)


if not admin.site.is_registered(Like):
    admin.site.register(Like)

if not admin.site.is_registered(Comment):
    admin.site.register(Comment)
