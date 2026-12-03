from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.utils.translation import gettext_lazy as _

from minersAll.accounts.models import Condition, HealthUser, Sex


class SignUpForm(UserCreationForm):

    class Meta(UserCreationForm.Meta):
        model = HealthUser
        fields = ("username", "email")


class OnboardingForm(forms.ModelForm):
    MIN_AGE = 16
    REQUIRED_FIELDS = ("date_of_birth", "sex", "activity_level")

    class Meta:
        model = HealthUser
        fields = (
            "date_of_birth",
            "sex",
            "activity_level",
            "conditions",
            "unit_preference",
            "show_high_gi_warnings",
        )
        widgets = {
            "date_of_birth": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "sex": forms.RadioSelect,
            "activity_level": forms.RadioSelect,
            "conditions": forms.CheckboxSelectMultiple,
            "unit_preference": forms.RadioSelect,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in self.REQUIRED_FIELDS:
            self.fields[name].required = True
        self.fields["sex"].choices = Sex.choices
        self.fields["activity_level"].choices = HealthUser.ActivityLevel.choices

    def clean_date_of_birth(self):
        date_of_birth = self.cleaned_data["date_of_birth"]
        age = HealthUser(date_of_birth=date_of_birth).age
        if age < 0:
            raise forms.ValidationError(_("Date of birth cannot be in the future."))
        if age < self.MIN_AGE:
            raise forms.ValidationError(
                _("You must be at least %(age)s years old to use Miner's All."),
                params={"age": self.MIN_AGE},
            )
        return date_of_birth

    def clean(self):
        cleaned_data = super().clean()
        sex = cleaned_data.get("sex")
        conditions = cleaned_data.get("conditions")
        if not sex or not conditions:
            return cleaned_data

        if any(condition.sex and condition.sex != sex for condition in conditions):
            self.add_error(
                "conditions",
                _("Some of the life stages you ticked don't apply to the biological sex you chose."),
            )

        codes = {condition.code for condition in conditions}
        if Condition.POSTMENOPAUSAL in codes and codes & {Condition.PREGNANT, Condition.BREASTFEEDING}:
            self.add_error(
                "conditions",
                _("Postmenopausal can't be combined with pregnancy or breastfeeding."),
            )

        return cleaned_data

