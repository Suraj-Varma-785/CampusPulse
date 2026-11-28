"""
Django Forms for DEHV Policy Management & Supporting Evidence Submission.
"""

from django import forms
import json
from dehv.models import (
    InstitutionalPolicy, PolicyDependency, ProposalEvidence,
    PolicyCategory, PolicySeverity, EvidenceType, EvidenceSource
)
from campuspulse_app.models import Department, Category


class PolicyConfigForm(forms.ModelForm):
    parameters_json = forms.CharField(
        widget=forms.Textarea(attrs={'rows': 4, 'class': 'form-control', 'placeholder': '{"threshold": 50000.0}'}),
        required=False,
        label="Rule Parameters (JSON Schema)",
        help_text="Provide numerical thresholds, budget caps, or attendee limits as a valid JSON object."
    )

    class Meta:
        model = InstitutionalPolicy
        fields = [
            'policy_id', 'name', 'category', 'rule_type', 'severity',
            'description', 'source_justification', 'is_active',
            'applicable_departments', 'applicable_categories'
        ]
        widgets = {
            'policy_id': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. R01'}),
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Descriptive Policy Name'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'rule_type': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. BUDGET_ITEMIZATION'}),
            'severity': forms.Select(attrs={'class': 'form-select'}),
            'description': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
            'source_justification': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Institutional reference / manual clause'}),
            'applicable_departments': forms.SelectMultiple(attrs={'class': 'form-select', 'style': 'height: 120px;'}),
            'applicable_categories': forms.SelectMultiple(attrs={'class': 'form-select', 'style': 'height: 120px;'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.parameters:
            try:
                self.fields['parameters_json'].initial = json.dumps(self.instance.parameters, indent=2)
            except Exception:
                self.fields['parameters_json'].initial = "{}"

    def clean_parameters_json(self):
        data = self.cleaned_data.get('parameters_json', '').strip()
        if not data:
            return {}
        try:
            parsed = json.loads(data)
            if not isinstance(parsed, dict):
                raise forms.ValidationError("Parameters must be a JSON object dictionary.")
            return parsed
        except json.JSONDecodeError as e:
            raise forms.ValidationError(f"Invalid JSON format: {e}")

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.parameters = self.cleaned_data.get('parameters_json', {})
        if commit:
            instance.save()
            self.save_m2m()
        return instance


class ProposalEvidenceForm(forms.ModelForm):
    class Meta:
        model = ProposalEvidence
        fields = [
            'evidence_type', 'source', 'text_value', 'numeric_value',
            'boolean_indicator', 'supporting_document'
        ]
        widgets = {
            'evidence_type': forms.Select(attrs={'class': 'form-select'}),
            'source': forms.Select(attrs={'class': 'form-select'}),
            'text_value': forms.Textarea(attrs={'rows': 3, 'class': 'form-control', 'placeholder': 'Record statement, declaration, or extracted text observation...'}),
            'numeric_value': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Optional confirmed amount or capacity value'}),
            'boolean_indicator': forms.Select(
                choices=[
                    ('', '-- Select Affirmative/Negative Indicator --'),
                    ('True', 'Affirmative / Confirmed / Approved'),
                    ('False', 'Negative / Declined / Denied'),
                ],
                attrs={'class': 'form-select'}
            ),
            'supporting_document': forms.ClearableFileInput(attrs={'class': 'form-control'}),
        }

    def clean_boolean_indicator(self):
        val = self.cleaned_data.get('boolean_indicator')
        if val == 'True' or val is True:
            return True
        elif val == 'False' or val is False:
            return False
        return None
