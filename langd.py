#!/usr/bin/env python3
import argparse
import json
import os
import sys
import unicodedata
from datetime import date, datetime, timedelta
from pathlib import Path

DATA_FILE = Path.home() / ".lang_daily.json"

JLPT_LEVELS = {"N5", "N4", "N3", "N2", "N1"}
MIN_CONTENT_LENGTH = 50
MIN_SCORE = 1
MAX_SCORE = 10


def count_effective_chars(text):
    count = 0
    for ch in text:
        cat = unicodedata.category(ch)
        if cat.startswith("L") or cat.startswith("N"):
            count += 1
    return count


def load_data():
    if not DATA_FILE.exists():
        return {"students": {}, "submissions": {}}
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def validate_date(date_str):
    try:
        return datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        print(f"错误: 日期格式无效，请使用 YYYY-MM-DD 格式: {date_str}", file=sys.stderr)
        sys.exit(1)


def validate_level(target_lang, level):
    if target_lang == "日语" and level not in JLPT_LEVELS:
        print(f"错误: 日语等级必须是 N5/N4/N3/N2/N1 之一: {level}", file=sys.stderr)
        sys.exit(1)


def validate_score(score):
    if not isinstance(score, int) or score < MIN_SCORE or score > MAX_SCORE:
        print(f"错误: 评分必须是 {MIN_SCORE} 到 {MAX_SCORE} 之间的整数: {score}", file=sys.stderr)
        sys.exit(1)


def cmd_add_student(args):
    data = load_data()
    name = args.name

    if name in data["students"]:
        print(f"错误: 学员 '{name}' 已存在", file=sys.stderr)
        sys.exit(1)

    validate_level(args.target, args.level)

    data["students"][name] = {
        "native": args.native,
        "target": args.target,
        "level": args.level,
        "joined_date": date.today().isoformat(),
    }
    save_data(data)
    print(f"已添加学员: {name}")
    print(f"  母语: {args.native}")
    print(f"  目标语言: {args.target}")
    print(f"  等级: {args.level}")


def cmd_submit(args):
    data = load_data()
    name = args.name

    if name not in data["students"]:
        print(f"错误: 学员 '{name}' 不存在，请先添加学员", file=sys.stderr)
        sys.exit(1)

    submit_date = validate_date(args.date).isoformat()
    content = args.content
    effective_len = count_effective_chars(content)

    if effective_len < MIN_CONTENT_LENGTH:
        print(f"错误: 内容至少需要 {MIN_CONTENT_LENGTH} 字（不含空格和标点），当前 {effective_len} 字", file=sys.stderr)
        sys.exit(1)

    if name not in data["submissions"]:
        data["submissions"][name] = {}

    data["submissions"][name][submit_date] = {
        "content": content,
        "feedback": None,
    }
    save_data(data)
    print(f"已提交 {name} 在 {submit_date} 的写作")
    print(f"  字数: {effective_len}")
    print(f"  内容: {content[:50]}..." if len(content) > 50 else f"  内容: {content}")


def cmd_feedback(args):
    data = load_data()
    name = args.name

    if name not in data["students"]:
        print(f"错误: 学员 '{name}' 不存在", file=sys.stderr)
        sys.exit(1)

    if name not in data["submissions"]:
        print(f"错误: 学员 '{name}' 没有任何提交记录", file=sys.stderr)
        sys.exit(1)

    feedback_date = validate_date(args.date).isoformat()

    if feedback_date not in data["submissions"][name]:
        print(f"错误: 学员 '{name}' 在 {feedback_date} 没有提交记录", file=sys.stderr)
        sys.exit(1)

    validate_score(args.score)

    if not isinstance(args.corrections, int) or args.corrections < 0:
        print(f"错误: 纠错数量必须是非负整数: {args.corrections}", file=sys.stderr)
        sys.exit(1)

    data["submissions"][name][feedback_date]["feedback"] = {
        "corrections": args.corrections,
        "score": args.score,
        "comment": args.comment,
    }
    save_data(data)
    print(f"已添加 {name} 在 {feedback_date} 的点评")
    print(f"  纠错数: {args.corrections}")
    print(f"  得分: {args.score}/10")
    print(f"  评语: {args.comment}")


def cmd_streak(args):
    data = load_data()
    name = args.name

    if name not in data["students"]:
        print(f"错误: 学员 '{name}' 不存在", file=sys.stderr)
        sys.exit(1)

    if name not in data["submissions"] or not data["submissions"][name]:
        print(f"{name} 的连续打卡天数: 0")
        return

    dates = sorted(
        [datetime.strptime(d, "%Y-%m-%d").date() for d in data["submissions"][name].keys()]
    )

    today = date.today()
    current_streak = 0
    check_date = today

    while True:
        if check_date in dates:
            current_streak += 1
            check_date -= timedelta(days=1)
        elif check_date == today:
            check_date -= timedelta(days=1)
        else:
            break

    max_streak = 0
    temp_streak = 1
    for i in range(1, len(dates)):
        if (dates[i] - dates[i - 1]).days == 1:
            temp_streak += 1
        else:
            max_streak = max(max_streak, temp_streak)
            temp_streak = 1
    max_streak = max(max_streak, temp_streak) if dates else 0

    print(f"{name} 的打卡统计:")
    print(f"  当前连续打卡: {current_streak} 天")
    print(f"  历史最长连续: {max_streak} 天")
    print(f"  累计提交: {len(dates)} 天")


def cmd_weekly_report(args):
    data = load_data()

    today = date.today()
    monday = today - timedelta(days=today.weekday())
    week_start = monday
    week_end = monday + timedelta(days=6)

    print(f"本周报告 ({week_start} 至 {week_end})")
    print("-" * 50)

    if not data["students"]:
        print("暂无学员")
        return

    report_lines = []
    for name, student_info in data["students"].items():
        submissions = data["submissions"].get(name, {})
        week_submissions = []
        for d_str, sub in submissions.items():
            d = datetime.strptime(d_str, "%Y-%m-%d").date()
            if week_start <= d <= week_end:
                week_submissions.append(sub)

        submit_count = len(week_submissions)
        scores = [
            s["feedback"]["score"]
            for s in week_submissions
            if s.get("feedback") and s["feedback"].get("score") is not None
        ]
        avg_score = sum(scores) / len(scores) if scores else 0.0

        report_lines.append((name, submit_count, avg_score, student_info))

    report_lines.sort(key=lambda x: (-x[1], -x[2]))

    for name, submit_count, avg_score, student_info in report_lines:
        score_str = f"{avg_score:.1f}/10" if avg_score > 0 else "暂无评分"
        level_str = f"[{student_info['level']}]" if student_info["level"] else ""
        print(f"{name} {level_str}")
        print(f"  提交次数: {submit_count}")
        print(f"  平均得分: {score_str}")
        print()


def main():
    parser = argparse.ArgumentParser(description="学语言打卡社区工具")
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_add = subparsers.add_parser("add-student", help="添加学员")
    p_add.add_argument("name", help="学员姓名")
    p_add.add_argument("--native", required=True, help="母语")
    p_add.add_argument("--target", required=True, help="目标语言")
    p_add.add_argument("--level", required=True, help="等级")
    p_add.set_defaults(func=cmd_add_student)

    p_submit = subparsers.add_parser("submit", help="提交每日写作")
    p_submit.add_argument("name", help="学员姓名")
    p_submit.add_argument("--date", required=True, help="提交日期 YYYY-MM-DD")
    p_submit.add_argument("--content", required=True, help="写作内容")
    p_submit.set_defaults(func=cmd_submit)

    p_feedback = subparsers.add_parser("feedback", help="老师点评")
    p_feedback.add_argument("name", help="学员姓名")
    p_feedback.add_argument("--date", required=True, help="点评日期 YYYY-MM-DD")
    p_feedback.add_argument("--corrections", required=True, type=int, help="纠错数量")
    p_feedback.add_argument("--score", required=True, type=int, help="评分 1-10")
    p_feedback.add_argument("--comment", required=True, help="评语")
    p_feedback.set_defaults(func=cmd_feedback)

    p_streak = subparsers.add_parser("streak", help="连续提交天数")
    p_streak.add_argument("name", help="学员姓名")
    p_streak.set_defaults(func=cmd_streak)

    p_report = subparsers.add_parser("weekly-report", help="本周报告")
    p_report.set_defaults(func=cmd_weekly_report)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
