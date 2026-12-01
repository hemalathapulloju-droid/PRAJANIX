from django import forms
from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError

from .models import HouseholdMember, RationCard, RationShop, User, CitizenProfile, mobile_validator


class LoginForm(forms.Form):
    identifier = forms.CharField(label="Mobile, email, Ration ID or Unique ID", max_length=120)
    password = forms.CharField(widget=forms.PasswordInput)


class RegisterForm(forms.ModelForm):
    mobile = forms.CharField(max_length=10, validators=[mobile_validator])
    email = forms.EmailField()
    password1 = forms.CharField(label="Password", widget=forms.PasswordInput)
    password2 = forms.CharField(label="Confirm password", widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = ["first_name", "last_name", "mobile", "email"]

    def clean_mobile(self):
        m = self.cleaned_data["mobile"]
        if User.objects.filter(mobile=m).exists():
            raise ValidationError("This mobile number is already registered.")
        return m

    def clean_email(self):
        e = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=e).exists():
            raise ValidationError("This email is already registered.")
        return e

    def clean(self):
        data = super().clean()
        p1, p2 = data.get("password1"), data.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "Passwords do not match.")
        if p1:
            candidate = User(first_name=data.get("first_name", ""), email=data.get("email"), mobile=data.get("mobile"))
            try:
                password_validation.validate_password(p1, candidate)
            except ValidationError as e:
                self.add_error("password1", e)
        return data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.username = self.cleaned_data["mobile"]
        user.role = User.Role.CITIZEN
        user.is_active = False  # activated after OTP verification
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
        return user


class OTPForm(forms.Form):
    code = forms.CharField(max_length=6, min_length=6, label="6-digit OTP")


class ResetRequestForm(forms.Form):
    identifier = forms.CharField(label="Mobile, email, Ration ID or Unique ID", max_length=120)


class ResetConfirmForm(forms.Form):
    code = forms.CharField(max_length=6, min_length=6, label="6-digit OTP")
    password1 = forms.CharField(label="New password", widget=forms.PasswordInput)
    password2 = forms.CharField(label="Confirm new password", widget=forms.PasswordInput)

    def __init__(self, *a, user=None, **kw):
        super().__init__(*a, **kw)
        self.user = user

    def clean(self):
        data = super().clean()
        if data.get("password1") != data.get("password2"):
            self.add_error("password2", "Passwords do not match.")
        elif data.get("password1"):
            try:
                password_validation.validate_password(data["password1"], self.user)
            except ValidationError as e:
                self.add_error("password1", e)
        return data


class ProfileForm(forms.ModelForm):
    address = forms.CharField(max_length=255, required=False)
    ward = forms.CharField(max_length=80, required=False)

    class Meta:
        model = User
        fields = ["first_name", "last_name", "email"]

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        p = getattr(self.instance, "profile", None) if self.instance.pk else None
        if p:
            self.fields["address"].initial = p.address
            self.fields["ward"].initial = p.ward

    def clean_email(self):
        e = (self.cleaned_data.get("email") or "").lower() or None
        if e and User.objects.filter(email__iexact=e).exclude(pk=self.instance.pk).exists():
            raise ValidationError("This email is already used by another account.")
        return e

    def save(self, commit=True):
        user = super().save(commit)
        prof, _ = CitizenProfile.objects.get_or_create(user=user)
        prof.address = self.cleaned_data.get("address", "")
        prof.ward = self.cleaned_data.get("ward", "")
        prof.save()
        return user


class StaffUserForm(forms.ModelForm):
    password = forms.CharField(widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = ["role", "first_name", "last_name", "mobile", "email", "unique_id"]

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.fields["role"].choices = [c for c in User.Role.choices if c[0] != "citizen"]
        self.fields["unique_id"].required = False

    def clean(self):
        data = super().clean()
        role = data.get("role")
        if role in User.OFFICIAL_ROLES and not data.get("unique_id"):
            self.add_error("unique_id", "Officials need a unique ID to log in.")
        if data.get("password"):
            try:
                password_validation.validate_password(data["password"])
            except ValidationError as e:
                self.add_error("password", e)
        return data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.username = user.unique_id or user.mobile or user.email
        user.mobile_verified = bool(user.mobile)
        user.set_password(self.cleaned_data["password"])
        if commit:
            user.save()
        return user


class RationCardForm(forms.ModelForm):
    holder_mobile = forms.CharField(max_length=10, label="Card holder's registered mobile")

    class Meta:
        model = RationCard
        fields = ["card_number", "shop", "category", "address"]

    def clean_holder_mobile(self):
        m = self.cleaned_data["holder_mobile"]
        user = User.objects.filter(mobile=m, is_active=True).first()
        if not user:
            raise ValidationError("No active registered citizen with this mobile number.")
        if user.role not in User.CITIZEN_ROLES:
            raise ValidationError("Only citizen accounts can hold a ration card.")
        if hasattr(user, "ration_card"):
            raise ValidationError("This citizen already holds a ration card.")
        self.holder = user
        return m

    def save(self, commit=True):
        card = super().save(commit=False)
        card.holder = self.holder
        if commit:
            card.save()
            self.holder.role = User.Role.RATION_HOLDER
            self.holder.save(update_fields=["role"])
        return card


class MemberForm(forms.ModelForm):
    date_of_birth = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))

    class Meta:
        model = HouseholdMember
        fields = ["name", "date_of_birth", "relation"]

    def clean_date_of_birth(self):
        from datetime import date
        d = self.cleaned_data["date_of_birth"]
        if d > date.today() or d.year < 1900:
            raise ValidationError("Enter a valid date of birth.")
        return d


class ShopForm(forms.ModelForm):
    owner_mobile = forms.CharField(max_length=10, required=False, label="Shop owner's mobile (existing shop-owner account)")

    class Meta:
        model = RationShop
        fields = ["name", "code", "address", "ward", "latitude", "longitude"]

    def clean_owner_mobile(self):
        m = self.cleaned_data.get("owner_mobile")
        self.owner = None
        if m:
            u = User.objects.filter(mobile=m, role=User.Role.SHOP_OWNER).first()
            if not u:
                raise ValidationError("No shop-owner account with this mobile. Create it in User management first.")
            if hasattr(u, "shop"):
                raise ValidationError("This owner already manages a shop.")
            self.owner = u
        return m

    def save(self, commit=True):
        shop = super().save(commit=False)
        shop.owner = self.owner
        if commit:
            shop.save()
        return shop
