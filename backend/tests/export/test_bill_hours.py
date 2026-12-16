from datetime import date
from decimal import Decimal

from app.export.bills import HourEntry, _allocate_hours, _assign_drawings


def test_drawing_owner_uses_sum_then_first_appearance_before_sorting() -> None:
    monday = date(2026, 12, 14)
    entries = [
        HourEntry("zoe", monday, "D1", "a", Decimal("2.5")),
        HourEntry("ann", monday, "D1", "b", Decimal(4)),
        HourEntry("zoe", monday, "d1", "c", Decimal("2.5")),
        HourEntry("zoe", monday, "D2", "d", Decimal(1)),
        HourEntry("ann", monday, "D2", "e", Decimal(1)),
    ]

    result = _allocate_hours(_assign_drawings(entries), monday)

    assert {row.user_name for row in result} == {"zoe"}
    assert sum(row.hours for row in result if row.day == monday) == 8
    assert sum(row.hours for row in result if row.day == date(2026, 12, 11)) == 3
    assert sum(row.hours for row in result if row.task.casefold() == "d1") == 9
    assert [(row.task, row.hours, row.description) for row in result] == [
        ("D1", 1, "a\nb\nc"),
        ("D2", 2, "d\ne"),
        ("D1", 8, "a\nb\nc"),
    ]
    assert entries[1].user_name == "ann"


def test_overflow_respects_existing_hours_weekends_and_submission_date() -> None:
    thursday = date(2026, 12, 10)
    friday = date(2026, 12, 11)
    monday = date(2026, 12, 14)
    entries = [
        HourEntry("zoe", date(2026, 12, 16), "D1", "", Decimal("10.25")),
        HourEntry("zoe", friday, "D2", "", Decimal("7.5")),
        HourEntry("ann", date(2026, 12, 13), "D3", "", Decimal(8)),
        HourEntry("zoe", thursday, "D4", "", Decimal(8)),
    ]

    result = _allocate_hours(entries, monday)

    assert [(row.user_name, row.day, row.task, row.hours) for row in result] == [
        ("ann", friday, "D3", 8),
        ("zoe", date(2026, 12, 9), "D4", 8),
        ("zoe", thursday, "D2", Decimal("7.5")),
        ("zoe", friday, "D1", Decimal("2.25")),
        ("zoe", monday, "D1", 8),
    ]
    assert sum(row.hours for row in result) == sum(row.hours for row in entries)


def test_sort_by_display_name_then_work_date_then_drawing() -> None:
    earlier = date(2026, 10, 30)
    later = date(2026, 11, 2)
    entries = [
        HourEntry("mai.tran", earlier, "B", "", Decimal(6)),
        HourEntry("mai_le", later, "A", "", Decimal(6)),
        HourEntry("mai_le", earlier, "Z", "", Decimal(3)),
        HourEntry("mai_le", earlier, "Y", "", Decimal(3)),
    ]

    result = _allocate_hours(entries, later)

    assert [(row.display_name, row.day, row.task) for row in result] == [
        ("Mai Le", earlier, "Y"),
        ("Mai Le", earlier, "Z"),
        ("Mai Le", later, "A"),
        ("Mai Tran", earlier, "B"),
    ]


def test_weekend_submission_and_fractional_hours() -> None:
    saturday = date(2026, 12, 12)
    entries = [
        HourEntry("ann", saturday, "D1", "", Decimal("7.9")),
        HourEntry("ann", date(2026, 12, 14), "D2", "", Decimal("0.1")),
    ]
    result = _allocate_hours(entries, saturday)
    assert [row.day for row in result] == [date(2026, 12, 11)] * 2
    assert sum(row.hours for row in result) == 8


def test_short_drawings_use_their_own_latest_edit_even_when_other_days_have_room() -> None:
    monday = date(2026, 12, 14)
    tuesday = date(2026, 12, 15)
    wednesday = date(2026, 12, 16)
    entries = [
        HourEntry("ann", tuesday, "A", "original", Decimal("2.25")),
        HourEntry("ann", monday, "a", "", Decimal(1)),
        HourEntry("ann", wednesday, "B", "", Decimal(4)),
        HourEntry("ann", monday, "C", "", Decimal(1)),
        HourEntry("zoe", monday, "Z", "", Decimal(2)),
        HourEntry("zoe", tuesday, "Z", "", Decimal(6)),
    ]

    result = _allocate_hours(entries, date(2026, 12, 18))

    assert result == [
        HourEntry("ann", monday, "C", "", Decimal(1)),
        HourEntry("ann", tuesday, "A", "original", Decimal("3.25")),
        HourEntry("ann", wednesday, "B", "", Decimal(4)),
        HourEntry("zoe", tuesday, "Z", "", Decimal(8)),
    ]


def test_future_entries_count_toward_hours_but_do_not_replace_a_valid_edit_date() -> None:
    friday = date(2026, 12, 11)
    monday = date(2026, 12, 14)
    later = date(2026, 12, 18)
    entries = [
        HourEntry("ann", later, "A", "", Decimal(2)),
        HourEntry("ann", friday, "A", "", Decimal(3)),
        HourEntry("ann", later, "B", "", Decimal(1)),
    ]

    assert _allocate_hours(entries, monday) == [
        HourEntry("ann", friday, "A", "", Decimal(5)),
        HourEntry("ann", monday, "B", "", Decimal(1)),
    ]


def test_same_day_conflicts_move_whole_short_drawings_to_nearest_available_day() -> None:
    monday = date(2026, 12, 14)
    friday = date(2026, 12, 11)
    entries = [
        HourEntry("ann", monday, "A", "", Decimal(3)),
        HourEntry("ann", monday, "B", "", Decimal(6)),
        HourEntry("ann", monday, "C", "", Decimal(2)),
        HourEntry("ann", friday, "D", "", Decimal(4)),
    ]

    assert _allocate_hours(entries, monday) == [
        HourEntry("ann", friday, "A", "", Decimal(3)),
        HourEntry("ann", friday, "D", "", Decimal(4)),
        HourEntry("ann", monday, "B", "", Decimal(6)),
        HourEntry("ann", monday, "C", "", Decimal(2)),
    ]


def test_overflow_goes_to_previous_workday_from_latest_edit() -> None:
    days = [date(2026, 12, n) for n in (14, 15, 16, 17)]
    entries = [
        HourEntry("ann", days[0], "D1", "move", Decimal("4.75")),
        HourEntry("ann", days[1], "D2", "", Decimal("7.5")),
        HourEntry("ann", days[2], "D1", "", Decimal(5)),
        HourEntry("ann", days[3], "d1", "", Decimal(6)),
    ]

    result = _allocate_hours(entries, days[-1])

    assert [(row.day, row.task, row.hours) for row in result] == [
        (days[1], "D2", Decimal("7.5")),
        (days[2], "D1", Decimal("7.75")),
        (days[3], "D1", 8),
    ]
    assert all(row.description == "move" for row in result if row.task == "D1")
    assert sum(row.hours for row in result) == sum(row.hours for row in entries)


def test_matching_rows_use_capacity_across_all_drawings_before_fallback() -> None:
    monday = date(2026, 12, 14)
    tuesday = date(2026, 12, 15)
    wednesday = date(2026, 12, 16)
    entries = [
        HourEntry("ann", monday, "A", "first", Decimal(1)),
        HourEntry("ann", monday, "B", "second", Decimal(2)),
        HourEntry("ann", tuesday, "A", "", Decimal(1)),
        HourEntry("ann", tuesday, "C", "", Decimal(6)),
        HourEntry("ann", wednesday, "B", "", Decimal(5)),
    ]

    result = _allocate_hours(entries, wednesday)

    assert [(row.description, row.day, row.hours) for row in result if row.description] == [
        ("first", tuesday, 2),
        ("second", wednesday, 7),
    ]
    assert sum(row.hours for row in result if row.day == tuesday) == 8
    assert sum(row.hours for row in result if row.day == wednesday) == 7


def test_multiple_drawings_start_on_latest_edit_and_spill_backwards() -> None:
    days = [date(2026, 11, n) for n in (2, 3, 4, 5, 6)]
    entries = [
        HourEntry("nga", day, code, "", Decimal(hours))
        for day, values in zip(days, [
            [("0163", "2"), ("0162", "3.25"), ("0163", "0.25")],
            [("0163", "3.75"), ("0164", "2.5")],
            [("0162", "6"), ("0163", "1")],
            [("0163", "2.75"), ("0164", "3.5")],
            [("0163", "1"), ("0165", "4.25")],
        ])
        for code, hours in values
    ]

    result = _allocate_hours(entries, days[-1])

    assert [row.day for row in result] == sorted(row.day for row in result)
    assert sorted((row.task, row.hours) for row in result) == [
        ("0162", Decimal("1.25")), ("0162", 8),
        ("0163", Decimal("2.75")), ("0163", 8),
        ("0164", 6), ("0165", Decimal("4.25")),
    ]
    assert [(row.day, row.hours) for row in result if row.task == "0163"] == [
        (days[3], Decimal("2.75")), (days[4], 8),
    ]
    assert [(row.day, row.hours) for row in result if row.task == "0162"] == [
        (days[0], Decimal("1.25")), (days[1], 8),
    ]
    dates = {row.day for row in result}
    assert all(day.weekday() < 5 and day <= days[-1] for day in dates)
    assert sorted(sum(row.hours for row in result if row.day == day) for day in dates) == [
        Decimal("1.25"), 6, 7, 8, 8
    ]


def test_full_days_precede_each_remainder_when_scheduling_back_across_weekends() -> None:
    tuesday = date(2026, 12, 15)
    entries = [
        HourEntry("ann", tuesday, "A", "", Decimal(18)),
        HourEntry("ann", tuesday, "B", "", Decimal(11)),
        HourEntry("ann", tuesday, "C", "", Decimal(9)),
    ]

    result = _allocate_hours(entries, tuesday)

    assert [(row.day.day, row.task, row.hours) for row in result] == [
        (7, "C", 1), (8, "C", 8),
        (9, "B", 3), (10, "B", 8),
        (11, "A", 2), (14, "A", 8), (15, "A", 8),
    ]


def test_exact_multiple_of_eight_stays_together_when_dates_overlap() -> None:
    monday = date(2026, 12, 14)
    friday = date(2026, 12, 11)
    entries = [
        HourEntry("ann", monday, "A", "", Decimal(16)),
        HourEntry("ann", friday, "B", "", Decimal(6)),
    ]

    result = _allocate_hours(entries, monday)

    assert [(row.day, row.task) for row in result] == [
        (date(2026, 12, 10), "B"), (friday, "A"), (monday, "A"),
    ]


def test_blank_codes_are_independent_and_descriptions_are_deduplicated() -> None:
    monday = date(2026, 12, 14)
    entries = [
        HourEntry("ann", monday, "", "visit", Decimal(1)),
        HourEntry("ann", monday, "", "review", Decimal(1)),
        HourEntry("ann", monday, "A", "notes", Decimal(2)),
        HourEntry("ann", monday, "a", "notes", Decimal(3)),
    ]
    result = _allocate_hours(entries, monday)
    assert result == entries[:2] + [HourEntry("ann", monday, "A", "notes", Decimal(5))]
