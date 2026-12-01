from django.core.exceptions import ValidationError as DjangoValidationError
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.utils import timezone
from rest_framework import serializers
from rest_framework.validators import UniqueValidator 

from .models import Link
User = get_user_model()
RESERVED_SLUGS = {'admin', 'api' , 'static'}

class RegisterSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(
        validators=[UniqueValidator(queryset=User.objects.all())]
    )
    password = serializers.CharField(write_only=True, required=True, validators=[validate_password])

    class Meta:
        model = User
        fields = ('id', 'username', 'email', 'password')

        def validate(Self,attrs):
            user = User(username = attrs["username"], email = attrs["email"])
            try:
                validate_password(attrs["password"],user)
            except DjangoValidationError as e:
                raise serializers.ValidationError({"password" : list(e.messages)})
            return attrs
        def create(self,validated_data):
            return User.objects.create_user(**validated_data)



class LinkSerializer(serializers.ModelSerializer):
    short_url = serializers.SerializerMethodField()
    click_count = serializers.SerializerMethodField()

    class Meta:
        model = Link
        fields = [
            'id',
            'original_url',
            'slug',
            'short_url',
            'expires_at',
            'click_count',
            'created_at',
        ]
        read_only_fields = ['created_at']

    def get_short_url(self, obj):
        return self.context["request"].build_absolute_uri(f"/{obj.slug}/")

    def get_click_count(self, obj):
        return getattr(obj, "click_count", 0)

    def validate_original_url(self, value):
        if not value.lower().startswith(("http://", "https://")):
            raise serializers.ValidationError("Only http and https URLs are allowed.")
        return value

    def validate_slug(self, value):
        if value.lower() in RESERVED_SLUGS:
            raise serializers.ValidationError("This slug is reserved.")
        return value

    def validate_expires_at(self, value):
        if value is not None and value <= timezone.now():
            raise serializers.ValidationError("Expiry must be in the future.")
        return value