from django import forms


class NuevaConversacionForm(forms.Form):
    asunto = forms.CharField(label="Asunto", max_length=120)
    texto = forms.CharField(label="Mensaje", max_length=2000, widget=forms.Textarea(attrs={"rows": 5}))

    def clean(self):
        datos = super().clean()
        for campo in ("asunto", "texto"):
            if campo in datos and not datos[campo].strip():
                self.add_error(campo, "Escribe un texto.")
        return datos


class RespuestaForm(forms.Form):
    texto = forms.CharField(label="Tu respuesta", max_length=2000, widget=forms.Textarea(attrs={"rows": 3}))

    def clean_texto(self):
        texto = self.cleaned_data["texto"].strip()
        if not texto:
            raise forms.ValidationError("Escribe un mensaje.")
        return texto
