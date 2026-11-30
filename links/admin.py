from django.contrib import admin

# Register your models here.
from .models import Click, Link
admin.site.register(Link)
admin.site.register(Click)

#the link and click models are registered here in the admin 
