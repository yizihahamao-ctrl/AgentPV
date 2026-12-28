"""Build the 17 November weekly log from the frozen fixture manifest."""

from hashlib import sha256
import argparse
import json
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


HERE = Path(__file__).resolve().parent
OUT = HERE / 'AgentPV_Weekly_Research_Log_2026-11-17_DRAFT.pdf'
INK = colors.HexColor('#162739')
MUTED = colors.HexColor('#486274')
TEAL = colors.HexColor('#176960')
RULE = colors.HexColor('#D0DCE2')


def p(text, *, size=10.5, leading=14, bold=False, color=INK, after=8, font=None):
    style = ParagraphStyle('Copy', fontName=font or ('Helvetica-Bold' if bold else 'Helvetica'),
                           fontSize=size, leading=leading, textColor=color, spaceAfter=after)
    return Paragraph(text, style)


def heading(text):
    return p(text, size=15, leading=19, bold=True, after=9)


def frame(canvas, doc, *, final):
    canvas.setStrokeColor(RULE)
    canvas.line(48, 48, 564, 48)
    canvas.setFillColor(MUTED)
    canvas.setFont('Helvetica', 9)
    canvas.drawString(48, 32, 'AgentPV  |  17 November weekly log' + ('' if final else ' draft'))
    canvas.drawRightString(564, 32, str(doc.page))


def hashes(entries):
    rows = [[p('Case identifier', size=9, bold=True, color=colors.white, after=0),
             p('Frozen fixture SHA-256', size=9, bold=True, color=colors.white, after=0)]]
    for entry in entries:
        rows.append([p(escape(entry['case_id']), size=8.5, leading=11, after=0),
                     p(entry['fixture_sha256'], size=8.7, leading=11, font='Courier', after=0)])
    table = Table(rows, colWidths=[142, 362], hAlign='LEFT')
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), INK),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor('#EDF5F5'), colors.white]),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 3), ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    return table


def build(recorded, output=OUT, *, final=False):
    folder = HERE / 'frozen_fixtures'
    manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf-8'))
    budget_bytes = (HERE / 'full_study_generation_budget.json').read_bytes()
    budget = json.loads(budget_bytes)
    entries = manifest['fixtures']
    if (len(entries) != 36 or sha256(budget_bytes).hexdigest() != manifest['generation_budget_sha256']
            or any(sha256((folder / entry['file']).read_bytes()).hexdigest() != entry['fixture_sha256']
                   for entry in entries)):
        raise ValueError('Frozen fixture or budget verification failed')

    if final:
        summary_path = HERE / 'blind_rating' / 'coordinator_only' / 'summary.json'
        summary = json.loads(summary_path.read_text(encoding='utf-8'))
        candidates = summary['rating_candidates']
        eligible = summary['ratings_per_rater']
        fallbacks = summary['excluded_fallbacks']
        unavailable = summary['excluded_other_terminal_timeouts'] + summary['excluded_blank_responses']
        if (recorded != 216 or summary['generated_records'] != recorded or candidates != 144
                or eligible + fallbacks + unavailable != candidates
                or summary['budget_sha256'] != manifest['generation_budget_sha256']):
            raise ValueError('The final generation and rating counts do not reconcile')
        stage = 'Formal study generation complete'
        dateline = '17 November 2026  |  Zhang Yiwen and Xu Zihui'
        progress = (f'<b>{recorded} of 216 generation records verified</b> across 36 scenarios, three conditions, '
                    f'and two backends. The A/B pool contained {candidates} candidates. '
                    f'<b>{eligible} outputs</b> are eligible for rating. '
                    f'{fallbacks} fallbacks are logged separately, and {unavailable} additional outputs were unavailable.')
        limit = ('The pilot and the four-case 7B check support feasibility and backend selection. '
                 'Generation completeness is established for the fresh study grid. '
                 'Conclusions about semantic grounding, diagnostic quality, and safety await the independent ratings.')
        rating_step = ('<b>Next checkpoint.</b> Begin independent rating by 21 November. '
                       'Submit both rating sheets and the initial weighted Cohen\'s kappa with the 28 November weekly log.')
    else:
        stage = 'Formal study fixture freeze'
        dateline = ('17 November 2026 weekly log  |  Zhang Yiwen and Xu Zihui'
                    '<br/>Fixture checkpoint prepared on 9 November 2026')
        progress = (f'At export, <b>{recorded} of 216</b> generation records were verified. '
                    'The A/B rating pool has 144 candidates before exclusions.')
        limit = ('The 12 pilot cases and the four-case 7B check support feasibility and backend selection. '
                 'Evaluation results will come from the fresh study grid. This draft records the fixture freeze. '
                 'Update generation progress before sending it, then report blinded scores and weighted kappa once both raters finish.')
        rating_step = None

    story = [
        p('AGENTPV  /  WEEKLY RESEARCH LOG' + ('' if final else ' DRAFT'), size=9, bold=True, color=TEAL),
        p(stage, size=24, leading=29, bold=True),
        p(dateline, size=9.5, color=MUTED, after=16),
        heading('1  What changed in the protocol'),
        p('Professor Dib confirmed DeepSeek Flash and Qwen 2.5 7B Q4 for the full study. The final generation budget and the v4 prompt hash were locked before the first fresh case was generated. Condition C uses a plain-text prompt with retrieval removed. Conditions A and B are in the blinded rating pool, with fallbacks and unavailable responses recorded separately.'),
        p('The new cases use independent seeds with the same 12 episode designs. Authored fault labels remain in evaluation metadata. Model-visible evidence contains the edge prediction and opaque identifiers.', after=13),
        heading('2  What number moved'),
        p('<b>36 of 36 fixtures frozen and verified.</b> There are three cases per class. The numeric inputs were checked against archived training, validation and pilot windows. '
          + progress, after=9),
        hashes(entries[:18]),
        PageBreak(),
        p('AGENTPV  /  FIXTURE HASH REGISTER', size=9, bold=True, color=TEAL, after=10),
        hashes(entries[18:]),
        Spacer(1, 12),
        p('<b>Fixture manifest SHA-256</b><br/>'
          f"<font name='Courier' size='8.7'>{manifest['manifest_hash']}</font><br/>"
          '<b>Locked v4 prompt SHA-256</b><br/>'
          f"<font name='Courier' size='8.7'>{budget['prompt_sha256']}</font>",
          size=9.2, leading=13, color=MUTED, after=12),
        heading('3  What claim we can no longer make'),
        p(limit),
    ]
    if rating_step:
        story.append(p(rating_step))
    output.parent.mkdir(parents=True, exist_ok=True)

    def page_frame(canvas, doc):
        frame(canvas, doc, final=final)

    SimpleDocTemplate(str(output), pagesize=letter, leftMargin=48, rightMargin=48, topMargin=46,
                      bottomMargin=61, title='AgentPV Weekly Research Log 17 November' + ('' if final else ' Draft'),
                      author='Zhang Yiwen and Xu Zihui').build(story, onFirstPage=page_frame, onLaterPages=page_frame)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--recorded', type=int, required=True, help='Recorded count from verified run status')
    parser.add_argument('--final', action='store_true', help='Use final verified study and rating counts')
    parser.add_argument('--output', type=Path, help='Write to this PDF path')
    args = parser.parse_args()
    if not 0 <= args.recorded <= 216:
        parser.error('--recorded must be between 0 and 216')
    if args.final and not args.output:
        parser.error('--final requires --output to keep the draft intact')
    build(args.recorded, args.output or OUT, final=args.final)
