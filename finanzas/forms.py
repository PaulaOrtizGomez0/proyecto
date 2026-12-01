


from django import forms


class FiltroFinancieroForm(forms.Form):

    desde = forms.DateField(
        label="Fecha inicial",
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(
            format="%Y-%m-%d",
            attrs={
                "type": "date",
                "class": "form-control"
            }
        )
    )

    hasta = forms.DateField(
        label="Fecha final",
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(
            format="%Y-%m-%d",
            attrs={
                "type": "date",
                "class": "form-control"
            }
        )
    )

    origen = forms.ChoiceField(
        label="Origen de los datos",
        choices=[
            ("REAL", "Datos reales"),
            ("SIMULADO", "Simulacion")
        ],
        widget=forms.Select(
            attrs={"class": "form-select"}
        )
    )

    def clean(self):

        datos = super().clean()

        desde = datos.get("desde")
        hasta = datos.get("hasta")

        if desde and hasta and desde > hasta:

            self.add_error(
                "hasta",
                "La fecha final debe ser igual o posterior a la inicial."
            )

        return datos

