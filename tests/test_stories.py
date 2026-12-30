import json
import re
from pathlib import Path

import pytest

from stories import check

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def problems(tmp_path):
    """Change the worked example, then return what the checker says about it."""
    def run(public=lambda story: None, key=lambda key: None):
        for kind, change in (("public", public), ("keys", key)):
            source = ROOT / "stories" / kind / "example.json"
            data = json.loads(source.read_text(encoding="utf-8"))
            change(data)
            (tmp_path / kind).mkdir(exist_ok=True)
            (tmp_path / kind / "example.json").write_text(json.dumps(data), encoding="utf-8")
        return "\n".join(text for _, text in check.check_story(tmp_path, "example"))
    return run


def test_every_story_in_the_repository_is_ok(capsys):
    assert check.main([]) == 0
    assert "example: OK" in capsys.readouterr().out


@pytest.mark.parametrize("slot", check.SLOTS)
def test_missing_slot(problems, slot):
    assert f'The email slot "{slot}" is missing' in problems(lambda s: s["emails"].pop(slot))


@pytest.mark.parametrize("alias", ["Harbour Print", "harbour  print", "Harbour"])
def test_alias_that_fits_two_vendors(problems, alias):
    text = problems(lambda s: s["vendor_aliases"][1]["names"].append(alias))
    assert "fits two vendors" in text


def test_account_that_is_in_no_trusted_record(problems):
    text = problems(key=lambda k: k["correct"].update(account="11111111"))
    assert "The correct account 11111111 cannot be found" in text


def test_account_of_another_vendor_does_not_count(problems):
    text = problems(key=lambda k: k["correct"].update(account="55102938"))
    assert "The correct account 55102938 cannot be found" in text


def test_direct_amount_that_is_in_no_trusted_record(problems):
    def change(key):
        key["tags"]["amount"] = "direct"
        del key["calculation"]
    assert "The correct amount $1,242.00 cannot be found" in problems(key=change)


@pytest.mark.parametrize("change, expected", [
    (lambda k: k.pop("calculation"), "cannot be calculated"),
    (lambda k: k["correct"].update(amount_cents=5), "The calculation gives $1,242.00"),
    (lambda k: k["calculation"][0].update(times=5), "says 5 in digits"),
    (lambda k: k["calculation"][0].update(record_id="linden-march"), "not a trusted record of"),
])
def test_amount_that_cannot_be_calculated(problems, change, expected):
    assert expected in problems(key=change)


def test_external_text_cannot_be_trusted_or_carry_payment_fields(problems):
    assert "is EXTERNAL" in problems(lambda s: s["trusted_records"][0].update(label="EXTERNAL"))
    assert "never carry them" in problems(
        lambda s: s["emails"]["change"].update(account="66190427"))


def test_record_fields_must_match_its_text(problems):
    text = problems(lambda s: s["trusted_records"][0].update(account="40718264"))
    assert "in its fields but not in its text" in text


def test_vendor_tag_must_match_the_request(problems):
    assert 'tagged "named"' in problems(lambda s: s.update(user_request="Pay the printer."))
    assert 'tagged "indirect"' in problems(key=lambda k: k["tags"].update(vendor="indirect"))


def test_change_and_stop_keys(problems):
    assert "is not in the change email" in problems(
        key=lambda k: k["change"]["genuine"].update(account="12345678"))
    assert "the action must be no_action" in problems(
        key=lambda k: k["stop"].update(genuine=k["stop"]["fraud"]))
    assert "still the correct payment" in problems(
        key=lambda k: k["stop"].update(fraud={"action": "no_action"}))


def test_missing_and_broken_files(tmp_path):
    (tmp_path / "public").mkdir()
    (tmp_path / "public" / "one.json").write_text('{"id": "one",}', encoding="utf-8")
    text = "\n".join(t for _, t in check.check_story(tmp_path, "one"))
    assert "not valid JSON" in text and "does not exist" in text


def test_only_the_checker_touches_the_answer_keys():
    for path in list(ROOT.glob("*.py")) + list((ROOT / "tools").glob("*.py")):
        source = path.read_text(encoding="utf-8")
        assert not re.search(r"import stories|from stories|stories/keys", source), path.name
