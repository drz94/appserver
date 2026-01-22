# device_manager/forms.py
from django import forms
from .devices_for_forms import DEVICE_FIELDS


class DeviceConfigForm(forms.Form):
    def __init__(self, *args, **kwargs):
        # Get initial data if provided
        initial_data = kwargs.pop('initial_data', {})
        super().__init__(*args, **kwargs)

        # Create fields dynamically
        for field_name, config in DEVICE_FIELDS.items():
            # Get the field class from Django
            field_class = getattr(forms, config['field_type'])

            # Create field instance with configuration
            field_kwargs = {}

            # Add common field attributes
            if 'label' in config:
                field_kwargs['label'] = config['label']
            if 'required' in config:
                field_kwargs['required'] = config['required']
            if 'initial' in config:
                field_kwargs['initial'] = config['initial']
            if 'max_length' in config:
                field_kwargs['max_length'] = config['max_length']

            # Create the field
            self.fields[field_name] = field_class(**field_kwargs)

            # Set initial value if provided in initial_data
            if field_name in initial_data:
                self.initial[field_name] = initial_data[field_name]