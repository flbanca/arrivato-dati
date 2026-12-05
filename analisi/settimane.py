# Settimane ISO (lunedì-domenica) con etichetta AAAA-Sxx. Le date sono giorni di Torino.
import datetime as dt

UN_GIORNO = dt.timedelta(days=1)


def etichetta(giorno):
    anno, sett, _ = giorno.isocalendar()
    return f"{anno}-S{sett:02d}"


def lunedi(etich):
    anno, sett = etich.split("-S")
    return dt.date.fromisocalendar(int(anno), int(sett), 1)


def giorni_di(etich):
    primo = lunedi(etich)
    return [primo + i * UN_GIORNO for i in range(7)]


def ultima_completa(oggi):
    """La settimana finita più di recente: quella prima della settimana di oggi."""
    return etichetta(oggi - dt.timedelta(days=oggi.weekday() + 7))


def finestra_google(etich):
    """Search Console arriva con 2-3 giorni di ritardo: la sua settimana va da sabato a venerdì."""
    return [g - 2 * UN_GIORNO for g in giorni_di(etich)]


def indietro(giorni, settimane):
    """I `settimane`×7 giorni che precedono `giorni`."""
    n = 7 * settimane
    return [giorni[0] - (n - i) * UN_GIORNO for i in range(n)]
