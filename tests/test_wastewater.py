"""Reading the wastewater report."""

import datetime as dt
import unittest

from helpers import PLACES

import wastewater
from errors import SourceError

HEAD = ('"Näytteen päivämäärä","Puhdistamo","Puhdistamon sijainti","Puhdistamon asiakasmäärä","Virtaama","Menetelmä",'
        '"Epävarmuus-tekijät","Virus","Jätevesitulos näytteestä","Normalisoitu RNA-lukumäärä"')
OLD_HEAD = HEAD.replace('"Virus",', "")


def report(*rows, head=HEAD):
    return "\n".join([head, *rows]) + "\n"


def row(date, plant, city, virus, result, rna, method="dPCR A"):
    return f'"{date}","{plant}","{city}","","","{method}","","{virus}","{result}","{rna}"'


def national(date, rna, virus="SARS-CoV-2", method="dPCR A"):
    return row(date, "Aggregoitu", "Aggregoitu", virus, "", rna, method)


class Samples(unittest.TestCase):
    def test_only_the_coronavirus_rows_are_read(self):
        text = report(
            national("2026-12-14", "13507", virus="Influenssa A"),
            national("2026-12-14", "142220"),
            national("2026-12-14", "552", virus="Influenssa B"),
            row("2026-12-14", "Viikinmäki", "Helsinki", "Influenssa A", "Havaittiin", "15763"),
            row("2026-12-14", "Viikinmäki", "Helsinki", "SARS-CoV-2", "Havaittiin", "134376"),
        )
        samples = wastewater.read_samples(text, PLACES)
        self.assertEqual(samples["fi"], {dt.date(2026, 12, 14): 142220})
        self.assertEqual(samples["helsinki"], {dt.date(2026, 12, 14): 134376})

    def test_a_file_without_the_virus_column_is_an_error(self):
        text = report('"2026-12-14","Aggregoitu","Aggregoitu","","","dPCR A","","","142220"', head=OLD_HEAD)
        with self.assertRaises(SourceError):
            wastewater.read_samples(text, PLACES)

    def test_little_or_nothing_found_is_zero(self):
        text = report(
            national("2026-06-08", "395"),
            row("2026-06-08", "Viikinmäki", "Helsinki", "SARS-CoV-2", "Havaittiin (alhainen määrä)", ""),
            row("2026-06-08", "Pått", "Vaasa", "SARS-CoV-2", "Ei havaittu", ""),
        )
        samples = wastewater.read_samples(text, PLACES)
        self.assertEqual(samples["helsinki"], {dt.date(2026, 6, 8): 0})
        self.assertEqual(samples["pohjanmaa"], {dt.date(2026, 6, 8): 0})

    def test_a_row_without_a_result_is_no_sample(self):
        text = report(national("2026-12-14", "142220"), row("2026-12-14", "Pått", "Vaasa", "SARS-CoV-2", "", ""))
        self.assertNotIn("pohjanmaa", wastewater.read_samples(text, PLACES))

    def test_samples_before_the_present_method_are_left_out(self):
        text = report(national("2024-12-16", "254503", method="qPCR C"), national("2024-12-30", "153857"))
        self.assertEqual(list(wastewater.read_samples(text, PLACES)["fi"]), [dt.date(2024, 12, 30)])

    def test_another_laboratory_method_is_an_error(self):
        # Figures of two methods cannot be compared with each other.
        text = report(national("2026-12-14", "142220"), national("2027-01-04", "9000", method="dPCR B"))
        with self.assertRaises(SourceError):
            wastewater.read_samples(text, PLACES)

    def test_two_plants_of_one_city_on_the_same_day_are_averaged(self):
        text = report(
            national("2025-11-24", "44262"),
            row("2025-11-24", "Viinikanlahti", "Vaasa", "SARS-CoV-2", "Havaittiin", "100"),
            row("2025-11-24", "Sulkavuori", "Vaasa", "SARS-CoV-2", "Havaittiin", "300"),
        )
        self.assertEqual(wastewater.read_samples(text, PLACES)["pohjanmaa"], {dt.date(2025, 11, 24): 200})

    def test_no_national_figure_is_an_error(self):
        with self.assertRaises(SourceError):
            wastewater.read_samples(report(row("2026-12-14", "Pått", "Vaasa", "SARS-CoV-2", "Havaittiin", "5")), PLACES)


class NewestReport(unittest.TestCase):
    def listing(self, *names):
        return [{"name": n, "type": "file", "download_url": "https://raw.example/data/" + n} for n in names]

    def test_the_newest_respiratory_report(self):
        names = [
            "Hengitystievirusten jätevesiseurannan viikkoraportti 2026-12-18.csv",
            "Hengitystievirusten jätevesiseurannan viikkoraportti 2026-12-11.csv",
            "Koronaviruksen jätevesiseurannan viikkoraportti 2026-12-25.csv",
            "Hengitystievirusten ohje.txt",
        ]
        self.assertEqual(
            wastewater.newest_report(self.listing(*names)),
            "https://raw.example/data/Hengitystievirusten%20j%C3%A4tevesiseurannan%20viikkoraportti%202026-12-18.csv",
        )

    def test_no_report_is_an_error(self):
        with self.assertRaises(SourceError):
            wastewater.newest_report(self.listing("Koronaviruksen jätevesiseurannan viikkoraportti 2026-12-25.csv"))


if __name__ == "__main__":
    unittest.main()
