"""
Générateur de rapports PDF - Design Premium B.I.S.T
Style: Tech & IA - Charte graphique Cyan/Violet
"""
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.colors import HexColor
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, PageBreak,
    Table, TableStyle, Flowable
)
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from typing import List, Dict
from datetime import datetime
import os


# =============================================================================
# COULEURS DE LA CHARTE GRAPHIQUE (Optimisées pour lisibilité sur fond blanc)
# =============================================================================
COLORS = {
    'primary_dark': HexColor('#0E1117'),      # Fond page de garde
    'secondary_dark': HexColor('#f5f7fa'),    # Fond encadrés (gris très clair)
    'cyan': HexColor('#0891b2'),              # Accent cyan (plus foncé pour lisibilité)
    'violet': HexColor('#7c3aed'),            # Accent violet
    'text_primary': HexColor('#1f2937'),      # Texte principal (gris très foncé)
    'text_secondary': HexColor('#4b5563'),    # Texte secondaire (gris moyen)
    'text_muted': HexColor('#6b7280'),        # Texte discret
    'white': HexColor('#ffffff'),
    'black': HexColor('#000000'),
    'gray_dark': HexColor('#374151'),
    'gray_medium': HexColor('#9ca3af'),
    'gray_light': HexColor('#e5e7eb'),
    'link_blue': HexColor('#2563eb'),         # Bleu lien plus visible
}


# =============================================================================
# ÉLÉMENTS GRAPHIQUES PERSONNALISÉS
# =============================================================================
class GradientBox(Flowable):
    """Boîte avec effet de bordure dégradée"""

    def __init__(self, width, height, content, padding=10):
        Flowable.__init__(self)
        self.width = width
        self.height = height
        self.content = content
        self.padding = padding

    def draw(self):
        # Fond sombre
        self.canv.setFillColor(COLORS['secondary_dark'])
        self.canv.roundRect(0, 0, self.width, self.height, 8, fill=1, stroke=0)

        # Bordure gauche dégradée (simulée)
        self.canv.setFillColor(COLORS['cyan'])
        self.canv.rect(0, 0, 4, self.height, fill=1, stroke=0)


class SectionDivider(Flowable):
    """Ligne de séparation élégante avec dégradé"""

    def __init__(self, width):
        Flowable.__init__(self)
        self.width = width
        self.height = 2

    def draw(self):
        # Ligne dégradée cyan vers violet
        self.canv.setStrokeColor(COLORS['cyan'])
        self.canv.setLineWidth(2)
        self.canv.line(0, 0, self.width * 0.3, 0)
        self.canv.setStrokeColor(COLORS['violet'])
        self.canv.line(self.width * 0.3, 0, self.width * 0.6, 0)
        self.canv.setStrokeColor(COLORS['gray_medium'])
        self.canv.line(self.width * 0.6, 0, self.width, 0)


class ArticleCard(Flowable):
    """Carte stylisée pour un article"""

    def __init__(self, width, height):
        Flowable.__init__(self)
        self.width = width
        self.height = height

    def draw(self):
        # Fond de la carte
        self.canv.setFillColor(HexColor('#1c2128'))
        self.canv.roundRect(0, 0, self.width, self.height, 6, fill=1, stroke=0)

        # Bordure supérieure dégradée
        self.canv.setStrokeColor(COLORS['cyan'])
        self.canv.setLineWidth(2)
        self.canv.line(10, self.height, self.width - 10, self.height)


# =============================================================================
# CLASSE PRINCIPALE
# =============================================================================
class PDFGenerator:
    """Générateur de rapports PDF Premium pour B.I.S.T"""

    def __init__(self):
        """Initialise le générateur de PDF"""
        self.styles = getSampleStyleSheet()
        self.page_width, self.page_height = A4
        self.margin = 2 * cm
        self.content_width = self.page_width - 2 * self.margin
        self._setup_custom_styles()
        self.keyword = ""

    def _setup_custom_styles(self):
        """Configure les styles personnalisés Premium"""

        # Style pour le logo B.I.S.T
        self.styles.add(ParagraphStyle(
            name='LogoTitle',
            fontSize=36,
            textColor=COLORS['cyan'],
            spaceAfter=5,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold',
            leading=40
        ))

        # Style pour le sous-titre du logo
        self.styles.add(ParagraphStyle(
            name='LogoSubtitle',
            fontSize=12,
            textColor=COLORS['text_secondary'],
            spaceAfter=30,
            alignment=TA_CENTER,
            fontName='Helvetica',
            leading=14
        ))

        # Style pour le titre principal de la page de garde
        self.styles.add(ParagraphStyle(
            name='CoverTitle',
            fontSize=28,
            textColor=COLORS['white'],
            spaceAfter=20,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold',
            leading=34
        ))

        # Style pour le mot-clé sur la page de garde
        self.styles.add(ParagraphStyle(
            name='CoverKeyword',
            fontSize=18,
            textColor=COLORS['cyan'],
            spaceAfter=15,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold',
            leading=22
        ))

        # Style pour la date
        self.styles.add(ParagraphStyle(
            name='CoverDate',
            fontSize=11,
            textColor=COLORS['text_secondary'],
            spaceAfter=10,
            alignment=TA_CENTER,
            fontName='Helvetica',
            leading=14
        ))

        # Style pour les titres de section
        self.styles.add(ParagraphStyle(
            name='SectionTitle',
            fontSize=18,
            textColor=COLORS['cyan'],
            spaceAfter=15,
            spaceBefore=20,
            fontName='Helvetica-Bold',
            leading=22
        ))

        # Style pour les titres d'articles
        self.styles.add(ParagraphStyle(
            name='ArticleTitle',
            fontSize=13,
            textColor=COLORS['white'],
            spaceAfter=8,
            fontName='Helvetica-Bold',
            leading=16
        ))

        # Style pour les métadonnées (auteurs, date)
        self.styles.add(ParagraphStyle(
            name='MetaData',
            fontSize=9,
            textColor=COLORS['text_secondary'],
            spaceAfter=6,
            fontName='Helvetica',
            leading=12
        ))

        # Style pour les labels (icônes textuelles)
        self.styles.add(ParagraphStyle(
            name='Label',
            fontSize=9,
            textColor=COLORS['violet'],
            spaceAfter=4,
            fontName='Helvetica-Bold',
            leading=11
        ))

        # Style pour le texte de synthèse
        self.styles.add(ParagraphStyle(
            name='SynthesisText',
            fontSize=11,
            textColor=COLORS['text_primary'],
            alignment=TA_JUSTIFY,
            spaceAfter=12,
            fontName='Helvetica',
            leading=16,
            firstLineIndent=0
        ))

        # Style pour le texte des articles
        self.styles.add(ParagraphStyle(
            name='ArticleText',
            fontSize=10,
            textColor=COLORS['text_secondary'],
            alignment=TA_JUSTIFY,
            spaceAfter=10,
            fontName='Helvetica',
            leading=14
        ))

        # Style pour les liens
        self.styles.add(ParagraphStyle(
            name='LinkStyle',
            fontSize=10,
            textColor=COLORS['link_blue'],
            spaceAfter=8,
            fontName='Helvetica-Bold',
            leading=12
        ))

        # Style pour le texte de l'encadré synthèse
        self.styles.add(ParagraphStyle(
            name='BoxText',
            fontSize=11,
            textColor=COLORS['text_primary'],
            alignment=TA_JUSTIFY,
            fontName='Helvetica',
            leading=16,
            leftIndent=15,
            rightIndent=15
        ))

        # Style pour l'en-tête de page
        self.styles.add(ParagraphStyle(
            name='HeaderStyle',
            fontSize=9,
            textColor=COLORS['text_secondary'],
            alignment=TA_LEFT,
            fontName='Helvetica'
        ))

        # Style pour le numéro de page
        self.styles.add(ParagraphStyle(
            name='PageNumber',
            fontSize=9,
            textColor=COLORS['text_secondary'],
            alignment=TA_CENTER,
            fontName='Helvetica'
        ))

    def _draw_header_footer(self, canvas, doc):
        """Dessine l'en-tête et le pied de page sur chaque page"""
        canvas.saveState()

        # En-tête
        # Logo B.I.S.T à gauche
        canvas.setFont('Helvetica-Bold', 14)
        canvas.setFillColor(COLORS['cyan'])
        canvas.drawString(self.margin, self.page_height - 1.2 * cm, "B.I.S.T")

        # Sujet de la veille à droite
        canvas.setFont('Helvetica', 9)
        canvas.setFillColor(COLORS['text_secondary'])
        subject_text = f"Veille: {self.keyword[:40]}{'...' if len(self.keyword) > 40 else ''}"
        canvas.drawRightString(self.page_width - self.margin, self.page_height - 1.2 * cm, subject_text)

        # Ligne de séparation de l'en-tête
        canvas.setStrokeColor(COLORS['gray_dark'])
        canvas.setLineWidth(0.5)
        canvas.line(self.margin, self.page_height - 1.5 * cm,
                    self.page_width - self.margin, self.page_height - 1.5 * cm)

        # Pied de page
        # Numéro de page
        canvas.setFont('Helvetica', 9)
        canvas.setFillColor(COLORS['text_secondary'])
        page_num = f"Page {doc.page}"
        canvas.drawCentredString(self.page_width / 2, 1 * cm, page_num)

        # Date de génération à gauche
        date_text = datetime.now().strftime('%d/%m/%Y')
        canvas.drawString(self.margin, 1 * cm, date_text)

        # Mention B.I.S.T à droite
        canvas.setFillColor(COLORS['cyan'])
        canvas.drawRightString(self.page_width - self.margin, 1 * cm, "Généré par B.I.S.T")

        canvas.restoreState()

    def _draw_cover_background(self, canvas, doc):
        """Dessine le fond de la page de garde"""
        canvas.saveState()

        # Fond sombre
        canvas.setFillColor(COLORS['primary_dark'])
        canvas.rect(0, 0, self.page_width, self.page_height, fill=1, stroke=0)

        # Cercle décoratif en haut à droite
        canvas.setFillColor(HexColor('#00d4ff10'))
        canvas.circle(self.page_width - 3 * cm, self.page_height - 4 * cm, 8 * cm, fill=1, stroke=0)

        # Cercle décoratif en bas à gauche
        canvas.setFillColor(HexColor('#7000ff10'))
        canvas.circle(3 * cm, 4 * cm, 6 * cm, fill=1, stroke=0)

        # Ligne décorative en haut
        canvas.setStrokeColor(COLORS['cyan'])
        canvas.setLineWidth(3)
        canvas.line(self.margin, self.page_height - 2 * cm,
                    self.page_width / 3, self.page_height - 2 * cm)

        canvas.restoreState()

    def generate_report(
        self,
        keyword: str,
        global_summary: str,
        article_summaries: List[Dict],
        output_path: str
    ) -> str:
        """
        Génère un rapport PDF Premium

        Args:
            keyword: Mot-clé de recherche
            global_summary: Résumé global de la veille
            article_summaries: Liste des résumés d'articles
            output_path: Chemin du fichier PDF

        Returns:
            Chemin du fichier PDF généré
        """
        try:
            self.keyword = keyword

            # Création du document PDF
            doc = SimpleDocTemplate(
                output_path,
                pagesize=A4,
                rightMargin=self.margin,
                leftMargin=self.margin,
                topMargin=2.5 * cm,
                bottomMargin=2 * cm
            )

            # Contenu du PDF
            story = []

            # Page de garde
            story.extend(self._create_cover_page(keyword))
            story.append(PageBreak())

            # Synthèse globale (section prioritaire)
            story.extend(self._create_synthesis_section(global_summary))
            story.append(PageBreak())

            # Résumés des articles
            story.extend(self._create_articles_section(article_summaries))

            # Construction du PDF avec en-têtes/pieds de page
            doc.build(
                story,
                onFirstPage=self._draw_cover_background,
                onLaterPages=self._draw_header_footer
            )

            return output_path

        except Exception as e:
            print(f"Erreur lors de la génération du PDF : {e}")
            import traceback
            traceback.print_exc()
            return ""

    def _create_cover_page(self, keyword: str) -> List:
        """Crée la page de garde Premium"""
        elements = []

        elements.append(Spacer(1, 4 * cm))

        # Logo B.I.S.T
        logo = Paragraph(
            '<font color="#00d4ff">B</font>.<font color="#00d4ff">I</font>.'
            '<font color="#7000ff">S</font>.<font color="#7000ff">T</font>',
            self.styles['LogoTitle']
        )
        elements.append(logo)

        # Sous-titre
        subtitle = Paragraph(
            "Be Informed · Science Trends",
            self.styles['LogoSubtitle']
        )
        elements.append(subtitle)

        elements.append(Spacer(1, 2 * cm))

        # Ligne décorative
        elements.append(SectionDivider(self.content_width))

        elements.append(Spacer(1, 2 * cm))

        # Titre du rapport
        title = Paragraph(
            "RAPPORT DE VEILLE SCIENTIFIQUE",
            self.styles['CoverTitle']
        )
        elements.append(title)

        elements.append(Spacer(1, 1 * cm))

        # Mot-clé
        keyword_text = Paragraph(
            f'« {keyword} »',
            self.styles['CoverKeyword']
        )
        elements.append(keyword_text)

        elements.append(Spacer(1, 2 * cm))

        # Date de génération
        date_text = Paragraph(
            f"Généré le {datetime.now().strftime('%d %B %Y à %H:%M')}",
            self.styles['CoverDate']
        )
        elements.append(date_text)

        # Nombre d'articles (sera ajouté dynamiquement)
        elements.append(Spacer(1, 3 * cm))

        # Badge "Powered by AI"
        ai_badge = Paragraph(
            '<font color="#6b7280">━━━ Powered by AI ━━━</font>',
            self.styles['CoverDate']
        )
        elements.append(ai_badge)

        return elements

    def _create_synthesis_section(self, global_summary: str) -> List:
        """Crée la section Synthèse Globale - compatible avec textes longs"""
        elements = []

        # Titre de section avec icône
        section_title = Paragraph(
            '◆ SYNTHÈSE GLOBALE',
            self.styles['SectionTitle']
        )
        elements.append(section_title)

        # Ligne décorative
        elements.append(SectionDivider(self.content_width * 0.4))
        elements.append(Spacer(1, 0.8 * cm))

        # Introduction
        intro = Paragraph(
            '<font color="#6b7280"><i>Cette synthèse présente les points clés '
            'identifiés à partir de l\'analyse des articles scientifiques.</i></font>',
            self.styles['MetaData']
        )
        elements.append(intro)
        elements.append(Spacer(1, 0.5 * cm))

        # Indicateur visuel de début de synthèse (barre cyan)
        start_bar = Table([['']], colWidths=[4])
        start_bar.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), COLORS['cyan']),
            ('LEFTPADDING', (0, 0), (-1, -1), 0),
            ('RIGHTPADDING', (0, 0), (-1, -1), 0),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ]))

        # Diviser le texte en paragraphes pour permettre les sauts de page
        paragraphs = global_summary.split('\n\n')
        for i, para_text in enumerate(paragraphs):
            if para_text.strip():
                # Remplacer les sauts de ligne simples par des <br/>
                formatted_text = para_text.strip().replace('\n', '<br/>')
                # Ajouter une bordure gauche via le style
                para = Paragraph(
                    f'<font color="#0891b2">│</font> {formatted_text}',
                    self.styles['SynthesisText']
                )
                elements.append(para)
                if i < len(paragraphs) - 1:
                    elements.append(Spacer(1, 0.3 * cm))

        elements.append(Spacer(1, 0.5 * cm))

        return elements

    def _create_articles_section(self, article_summaries: List[Dict]) -> List:
        """Crée la section des articles avec design moderne"""
        elements = []

        # Titre de section
        section_title = Paragraph(
            f'◆ ARTICLES ANALYSÉS ({len(article_summaries)})',
            self.styles['SectionTitle']
        )
        elements.append(section_title)

        # Ligne décorative
        elements.append(SectionDivider(self.content_width * 0.4))
        elements.append(Spacer(1, 0.5 * cm))

        # Parcours des articles
        for idx, article in enumerate(article_summaries, 1):
            elements.extend(self._create_article_card(idx, article))

            # Espacement entre les articles
            if idx < len(article_summaries):
                elements.append(Spacer(1, 0.8 * cm))

        return elements

    def _create_article_card(self, idx: int, article: Dict) -> List:
        """Crée une carte stylisée pour un article"""
        elements = []

        # Numéro de l'article avec badge
        article_num = Paragraph(
            f'<font color="#0891b2">▸ ARTICLE {idx}</font>',
            self.styles['Label']
        )
        elements.append(article_num)
        elements.append(Spacer(1, 0.2 * cm))

        # Titre de l'article
        title = Paragraph(
            article['title'],
            self.styles['ArticleTitle']
        )
        elements.append(title)
        elements.append(Spacer(1, 0.3 * cm))

        # Métadonnées dans un tableau
        # Auteurs
        authors_text = ", ".join(article['authors'][:3])
        if len(article['authors']) > 3:
            authors_text += f" <font color='#6b7280'>+{len(article['authors']) - 3} autres</font>"

        meta_data = [
            [
                Paragraph('<font color="#7c3aed">✎</font> <font color="#4b5563">Auteurs:</font>', self.styles['MetaData']),
                Paragraph(f'<font color="#1f2937">{authors_text}</font>', self.styles['MetaData'])
            ],
            [
                Paragraph('<font color="#7c3aed">◷</font> <font color="#4b5563">Publication:</font>', self.styles['MetaData']),
                Paragraph(f'<font color="#1f2937">{article["published"]}</font>', self.styles['MetaData'])
            ]
        ]

        meta_table = Table(meta_data, colWidths=[2.5 * cm, self.content_width - 3 * cm])
        meta_table.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 0),
            ('RIGHTPADDING', (0, 0), (-1, -1), 5),
            ('TOPPADDING', (0, 0), (-1, -1), 2),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
        ]))
        elements.append(meta_table)
        elements.append(Spacer(1, 0.4 * cm))

        # Résumé de l'article
        summary_label = Paragraph(
            '<font color="#7c3aed">◈</font> <font color="#0891b2">Résumé:</font>',
            self.styles['Label']
        )
        elements.append(summary_label)
        elements.append(Spacer(1, 0.2 * cm))

        summary_text = article['summary'].replace('\n', '<br/>')
        summary = Paragraph(summary_text, self.styles['ArticleText'])
        elements.append(summary)
        elements.append(Spacer(1, 0.4 * cm))

        # Lien arXiv stylisé
        link_text = Paragraph(
            f'<font color="#7000ff">🔗</font> '
            f'<a href="{article["pdf_url"]}" color="#58a6ff">'
            f'<u>Consulter sur arXiv →</u></a>',
            self.styles['LinkStyle']
        )
        elements.append(link_text)

        # Ligne de séparation fine
        elements.append(Spacer(1, 0.3 * cm))
        separator_table = Table([['']], colWidths=[self.content_width])
        separator_table.setStyle(TableStyle([
            ('LINEBELOW', (0, 0), (-1, -1), 0.5, COLORS['gray_dark']),
        ]))
        elements.append(separator_table)

        return elements


def generate_pdf_report(
    keyword: str,
    global_summary: str,
    article_summaries: List[Dict],
    output_dir: str = "reports"
) -> str:
    """
    Fonction helper pour générer un rapport PDF Premium

    Args:
        keyword: Mot-clé de recherche
        global_summary: Résumé global
        article_summaries: Liste des résumés d'articles
        output_dir: Répertoire de sortie

    Returns:
        Chemin du fichier PDF généré
    """
    # Création du répertoire si nécessaire
    os.makedirs(output_dir, exist_ok=True)

    # Nom du fichier PDF
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    safe_keyword = "".join(c if c.isalnum() or c in (' ', '-', '_') else '_' for c in keyword)
    filename = f"BIST_rapport_{safe_keyword.replace(' ', '_')}_{timestamp}.pdf"
    output_path = os.path.join(output_dir, filename)

    # Génération du PDF
    generator = PDFGenerator()
    return generator.generate_report(keyword, global_summary, article_summaries, output_path)
