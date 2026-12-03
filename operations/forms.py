from django import forms

from operations.models import InventoryItem
from operations.models import StaffProfile


class InventoryItemForm(forms.ModelForm):
    stock_reason = forms.CharField(max_length=240, required=False, label="Stock change reason")

    class Meta:
        model = InventoryItem
        fields = ("name", "category", "unit", "quantity", "reorder_level", "is_active")
        widgets = {
            "quantity": forms.NumberInput(attrs={"step": "0.01", "min": "0"}),
            "reorder_level": forms.NumberInput(attrs={"step": "0.01", "min": "0"}),
        }

    def clean(self):
        cleaned = super().clean()
        quantity = cleaned.get("quantity")
        reorder_level = cleaned.get("reorder_level")
        if (quantity is not None and quantity < 0) or (reorder_level is not None and reorder_level < 0):
            raise forms.ValidationError("Stock quantity and reorder level cannot be negative.")
        old_quantity = self.instance.quantity if self.instance.pk else 0
        if cleaned.get("quantity", old_quantity) != old_quantity and not cleaned.get("stock_reason", "").strip():
            self.add_error("stock_reason", "Explain the stock change so the inventory history stays clear.")
        return cleaned


class InventoryAdjustmentForm(forms.Form):
    quantity_delta = forms.DecimalField(
        max_digits=10,
        decimal_places=2,
        label="Stock change (+ receive / − use)",
        widget=forms.NumberInput(attrs={"step": "0.01"}),
    )
    reason = forms.CharField(max_length=240, widget=forms.TextInput(attrs={"placeholder": "Delivery, spoilage, stock count…"}))

    def clean_quantity_delta(self):
        value = self.cleaned_data["quantity_delta"]
        if value == 0:
            raise forms.ValidationError("Enter a nonzero stock change.")
        return value


class BalanceChangeForm(forms.Form):
    delta = forms.IntegerField(label="Change (+ add / − redeem)")
    reason = forms.CharField(max_length=240)

    def clean_delta(self):
        delta = self.cleaned_data["delta"]
        if delta == 0:
            raise forms.ValidationError("Enter a nonzero balance change.")
        return delta


class StaffSelfProfileForm(forms.Form):
    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150, required=False)
    contact_number = forms.CharField(max_length=32, required=False)

    def __init__(self, *args, user=None, profile=None, **kwargs):
        self.user = user
        self.profile = profile
        initial = kwargs.pop("initial", {})
        if user:
            initial.update(first_name=user.first_name, last_name=user.last_name)
        if profile:
            initial["contact_number"] = profile.contact_number
        super().__init__(*args, initial=initial, **kwargs)

    def save(self):
        self.user.first_name = self.cleaned_data["first_name"]
        self.user.last_name = self.cleaned_data["last_name"]
        self.user.save(update_fields=["first_name", "last_name"])
        self.profile.contact_number = self.cleaned_data["contact_number"]
        self.profile.save(update_fields=["contact_number"])
        return self.profile
