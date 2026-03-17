"""Seed data for development and demonstration.

Creates realistic Finnish municipal AI system data for Tampere.
Based on real-world patterns from Finnish municipality AI deployments.

EU AI Act note: All three high-risk systems are Annex III category 5
(essential public services / social benefits / education).
FRIA assessments are created for all high-risk systems as required
by Art. 27 EU AI Act.
"""

from __future__ import annotations

import logging
from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import hash_password
from app.models import AISystem, FRIAAssessment, Municipality, User

logger = logging.getLogger(__name__)


async def seed_if_empty(db: AsyncSession) -> bool:
    """Seed the database with demo data if it is empty.

    Checks if any municipalities exist before seeding to prevent
    duplicate data on restarts.

    Args:
        db: Async database session.

    Returns:
        True if seeding was performed, False if data already existed.
    """
    result = await db.execute(select(Municipality).limit(1))
    if result.scalar_one_or_none() is not None:
        logger.info("Database already has data — skipping seed")
        return False

    logger.info("Seeding database with Tampere demo data...")
    await _seed_tampere(db)
    await _seed_users(db)
    await db.commit()
    logger.info("Seeding complete")
    return True


async def _seed_tampere(db: AsyncSession) -> None:
    """Create Tampere municipality and its AI systems.

    Args:
        db: Database session.
    """
    # --- Municipality ---
    tampere = Municipality(
        id="550e8400-e29b-41d4-a716-446655440000",
        name="Tampereen kaupunki",
        name_en="City of Tampere",
        name_sv="Tammerfors stad",
        country_code="FI",
        population=244223,
        contact_email="kirjaamo@tampere.fi",
        website="https://www.tampere.fi",
        complaint_portal_url="https://www.tampere.fi/asiointi-ja-neuvonta",
        data_protection_officer="tietosuoja@tampere.fi",
        ai_register_url="https://www.tampere.fi/kaupunki-ja-paatoksenteko/talous-ja-strategia/digitalisaatio/tekoaly",
        is_active=True,
    )
    db.add(tampere)
    await db.flush()

    # --- AI System 1: Daycare placement (HIGH RISK — Annex III/5) ---
    # This system allocates daycare places to children. Direct impact on families.
    daycare = AISystem(
        id="650e8400-e29b-41d4-a716-446655440001",
        municipality_id=tampere.id,
        name="Päivähoitopaikkojen kohdentamisjärjestelmä",
        name_en="Daycare Placement Allocation System",
        name_sv="System för tilldelning av dagvårdsplatser",
        description=(
            "Järjestelmä avustaa päivähoitopaikkojen kohdentamisessa perheiden hakemustietojen perusteella. "
            "Se pisteyttää hakemuksia lakisääteisten kriteerien (varhaiskasvatuslaki 540/2018) mukaan "
            "ja ehdottaa sijoituksia. Lopullinen päätös on aina virkamiehen tekemä."
        ),
        description_en=(
            "The system assists in allocating daycare places based on families' application data. "
            "It scores applications according to statutory criteria (Early Childhood Education Act 540/2018) "
            "and suggests placements. Final decisions are always made by a civil servant."
        ),
        description_sv=(
            "Systemet hjälper till med att fördela dagvårdsplatser baserat på familjers ansökningsdata. "
            "Det poängsätter ansökningar enligt lagstadgade kriterier och föreslår placeringar. "
            "Slutliga beslut fattas alltid av en tjänsteman."
        ),
        provider="Tampereen kaupunki / Tietohallinto",
        purpose=(
            "Nopeuttaa ja yhdenmukaistaa päivähoitopaikkojen kohdentamista varhaiskasvatuksessa. "
            "Varmistaa, että lakisääteiset etusijajärjestyskriterit toteutuvat tasapuolisesti."
        ),
        purpose_en=(
            "To speed up and standardise daycare place allocation in early childhood education. "
            "Ensures statutory priority criteria are applied consistently."
        ),
        purpose_sv=(
            "Att påskynda och standardisera tilldelningen av dagvårdsplatser. "
            "Säkerställer att lagstadgade prioriteringskriterier tillämpas konsekvent."
        ),
        department="Varhaiskasvatuspalvelut",
        risk_category="high",
        eu_ai_act_category="annex_iii_5",  # Essential public services — education
        is_decision_making=True,
        human_oversight_description=(
            "Jokainen sijoitusehdotus tarkistetaan varhaiskasvatuksen virkailijan toimesta ennen päätöksentekoa. "
            "Virkailija voi ohittaa järjestelmän suosituksen. Päätökset kirjataan järjestelmään perusteluineen."
        ),
        human_oversight_description_en=(
            "Every placement proposal is reviewed by an early childhood education officer before a decision is made. "
            "The officer can override the system's recommendation. Decisions are recorded with reasons."
        ),
        human_oversight_description_sv=(
            "Varje placeringsförslag granskas av en tjänsteman inom förskolan innan beslut fattas. "
            "Tjänstemannen kan åsidosätta systemets rekommendation. Beslut registreras med motiveringar."
        ),
        data_sources=(
            "Lasten syntymätiedot, perheen asuinosoite, vanhempien työ-/opiskelutilanne, "
            "erityistarpeet, hakemuksen saapumisaika, aiemmat hoitosuhteet"
        ),
        data_subjects="Lapset (0–6 v.) ja heidän huoltajansa",
        transparency_measures=(
            "Päätöskirjeessä kerrotaan, mitä kriteereitä on sovellettu. "
            "Hakija voi pyytää selvitystä pisteytyksestä. "
            "Järjestelmä on auditoitu vuosittain ulkopuolisen tahon toimesta. "
            "EU AI Act Art. 49 rekisteröinti tehty."
        ),
        deployment_date=date(2022, 8, 1),
        last_audit_date=date(2025, 3, 15),
        status="active",
        vendor=None,
        documentation_url="https://www.tampere.fi/varhaiskasvatus/paikkahakemus",
        source_code_url=None,
    )
    db.add(daycare)

    # --- AI System 2: Customer service chatbot (LIMITED RISK) ---
    chatbot = AISystem(
        id="650e8400-e29b-41d4-a716-446655440002",
        municipality_id=tampere.id,
        name="Asiakaspalveluchatbot Tamppi",
        name_en="Customer Service Chatbot Tamppi",
        name_sv="Kundtjänstchattbot Tamppi",
        description=(
            "Tamppi on Tampereen kaupungin verkkosivuilla toimiva tekoälypohjainen chatbot, "
            "joka vastaa yleisiin kysymyksiin kaupungin palveluista suomeksi ja englanniksi. "
            "Chatbot ei tee päätöksiä — se ohjaa kansalaisen oikean palvelun tai virkamiehen luo."
        ),
        description_en=(
            "Tamppi is an AI-powered chatbot on the City of Tampere website that answers "
            "general questions about city services in Finnish and English. "
            "The chatbot does not make decisions — it directs citizens to the right service or official."
        ),
        description_sv=(
            "Tamppi är en AI-driven chattbot på Tammerfors stads webbplats som svarar på "
            "allmänna frågor om stadens tjänster på finska och engelska. "
            "Chattboten fattar inga beslut — den hänvisar medborgare till rätt tjänst."
        ),
        provider="Futurice Oy",
        purpose=(
            "Parantaa kansalaisten pääsyä kaupungin palvelutietoihin 24/7 "
            "ja vähentää asiakaspalvelun puhelinkuormaa."
        ),
        purpose_en=(
            "To improve citizens' access to city service information 24/7 "
            "and reduce the customer service phone load."
        ),
        purpose_sv=(
            "Att förbättra medborgarnas tillgång till information om stadens tjänster dygnet runt "
            "och minska telefonbelastningen på kundtjänsten."
        ),
        department="Konsernipalvelut / Digipalvelut",
        risk_category="limited",
        eu_ai_act_category=None,
        is_decision_making=False,
        human_oversight_description=(
            "Chatbotin vastauksia seurataan viikoittain laadunvarmistuksena. "
            "Kansalainen voi milloin tahansa pyytää yhteyden ihmispalveluun."
        ),
        human_oversight_description_en=(
            "Chatbot responses are monitored weekly for quality assurance. "
            "Citizens can request human service at any time."
        ),
        human_oversight_description_sv=(
            "Chattbotens svar övervakas veckovis för kvalitetssäkring. "
            "Medborgare kan när som helst begära mänsklig service."
        ),
        data_sources="Tampereen kaupungin palvelutietokanta, FAQ-tietokanta, verkkosivujen sisältö",
        data_subjects="Tampereen kaupungin verkkosivujen kävijät (henkilötietoja ei kerätä)",
        transparency_measures=(
            "Chatbot esittäytyy aina tekoälyksi ensimmäisessä viestissään (Art. 50 EU AI Act). "
            "Kansalainen ohjataan ihmispalveluun tarvittaessa."
        ),
        deployment_date=date(2023, 9, 1),
        last_audit_date=date(2025, 9, 1),
        status="active",
        vendor="Futurice Oy",
        documentation_url=None,
        source_code_url=None,
    )
    db.add(chatbot)

    # --- AI System 3: Building permit pre-processing (HIGH RISK — Annex III/5) ---
    building_permit = AISystem(
        id="650e8400-e29b-41d4-a716-446655440003",
        municipality_id=tampere.id,
        name="Rakennuslupien automaattinen esikäsittely",
        name_en="Building Permit Automated Pre-processing",
        name_sv="Automatisk förbehandling av bygglov",
        description=(
            "Järjestelmä analysoi saapuvat rakennuslupahakemukset ja tarkistaa automaattisesti "
            "hakemuksen täydellisyyden, asemakaavamääräysten yhteensopivuuden ja viranomaisvaatimusten "
            "täyttymisen. Järjestelmä antaa esikäsittelypäätöksen (täydennettävä / voidaan käsitellä), "
            "jonka rakennustarkastaja vahvistaa tai hylkää."
        ),
        description_en=(
            "The system analyses incoming building permit applications and automatically checks "
            "completeness, compliance with local plan regulations, and fulfilment of authority requirements. "
            "The system gives a pre-processing decision (needs supplementing / can be processed), "
            "which a building inspector confirms or rejects."
        ),
        description_sv=(
            "Systemet analyserar inkommande bygglovsansökningar och kontrollerar automatiskt "
            "fullständighet, överensstämmelse med detaljplanebestämmelser och uppfyllande av myndighetskrav. "
            "Systemet ger ett förbehandlingsbeslut som en byggnadsinspektör bekräftar eller avslår."
        ),
        provider="Cloudia Oy",
        purpose=(
            "Nopeuttaa rakennuslupaprosessia ja varmistaa hakemuksen formaalinen oikeellisuus "
            "ennen rakennustarkastajan käsittelyä. Tavoite on puolittaa käsittelyaika."
        ),
        purpose_en=(
            "To speed up the building permit process and ensure formal correctness "
            "before inspector review. The target is to halve processing time."
        ),
        purpose_sv=(
            "Att påskynda bygglovsprocessen och säkerställa formell korrekthet "
            "innan inspektörsgranskning. Målet är att halvera handläggningstiden."
        ),
        department="Rakennusvalvonta",
        risk_category="high",
        eu_ai_act_category="annex_iii_5",  # Essential public services
        is_decision_making=True,
        human_oversight_description=(
            "Rakennustarkastaja tarkistaa kaikki järjestelmän esikäsittelypäätökset. "
            "Lopullinen päätös lupahakemuksesta on aina ihmisen tekemä. "
            "Hakija saa aina kirjallisen päätöksen perusteluineen."
        ),
        human_oversight_description_en=(
            "A building inspector reviews all pre-processing decisions. "
            "The final decision on a permit application is always made by a human. "
            "Applicants always receive a written decision with reasons."
        ),
        human_oversight_description_sv=(
            "En byggnadsinspektör granskar alla förbehandlingsbeslut. "
            "Det slutliga beslutet om en ansökan fattas alltid av en människa. "
            "Sökande får alltid ett skriftligt beslut med motiveringar."
        ),
        data_sources=(
            "Hakemustiedot, asemakaavadata (Tampere WMS), kiinteistörekisteri, "
            "aiemmat rakennusluvat, ympäristönsuojelumääräykset"
        ),
        data_subjects="Rakennuslupahakijat (yksityishenkilöt ja yritykset)",
        transparency_measures=(
            "Hakijalle kerrotaan, että hakemus käy läpi automaattisen esikäsittelyn. "
            "Esikäsittelypäätöksen perusteet ovat nähtävillä hakijaportaalissa. "
            "Hakija voi pyytää ihmiskäsittelyä missä vaiheessa tahansa."
        ),
        deployment_date=date(2024, 1, 15),
        last_audit_date=date(2025, 1, 15),
        status="active",
        vendor="Cloudia Oy",
        documentation_url="https://www.tampere.fi/rakentaminen-ja-maankaytto/rakennusvalvonta",
        source_code_url=None,
    )
    db.add(building_permit)

    # --- AI System 4: Traffic light optimisation (MINIMAL RISK) ---
    traffic = AISystem(
        id="650e8400-e29b-41d4-a716-446655440004",
        municipality_id=tampere.id,
        name="Liikennevalojen adaptiivinen ohjausjärjestelmä",
        name_en="Adaptive Traffic Light Control System",
        name_sv="Adaptivt trafiksignalstyrsystem",
        description=(
            "Tekoäly optimoi liikennevalo-ohjausta reaaliaikaisen liikennetilanteen perusteella "
            "tavoitteena sujuvoittaa liikennettä ja vähentää päästöjä. "
            "Järjestelmä ei kerää henkilötietoja eikä vaikuta yksittäisiin kansalaisiin."
        ),
        description_en=(
            "AI optimises traffic light control based on real-time traffic conditions "
            "to improve traffic flow and reduce emissions. "
            "The system does not collect personal data and does not affect individual citizens."
        ),
        description_sv=(
            "AI optimerar trafiksignalstyrning baserat på realtidstrafikförhållanden "
            "för att förbättra trafikflödet och minska utsläpp. "
            "Systemet samlar inte in personuppgifter och påverkar inte enskilda medborgare."
        ),
        provider="Siemens Mobility Oy",
        purpose=(
            "Vähentää ruuhkia ja päästöjä Tampereen keskeisillä liikennesolmukohdilla."
        ),
        purpose_en="To reduce congestion and emissions at Tampere's key traffic nodes.",
        purpose_sv="Att minska trängsel och utsläpp vid Tammerfors viktigaste trafiknoder.",
        department="Kaupunkiympäristön palvelualue / Liikenne",
        risk_category="minimal",
        eu_ai_act_category=None,
        is_decision_making=False,
        human_oversight_description=(
            "Liikennesuunnittelijat seuraavat järjestelmän toimintaa etähallintakeskuksesta. "
            "Manuaalinen ohitus on mahdollinen erityistilanteiden (tapahtumat, onnettomuudet) varalta."
        ),
        human_oversight_description_en=(
            "Traffic planners monitor the system from a remote control centre. "
            "Manual override is available for special situations (events, accidents)."
        ),
        human_oversight_description_sv=(
            "Trafikplanerare övervakar systemet från ett fjärrkontrollcenter. "
            "Manuell åsidosättning är möjlig för specialsituationer."
        ),
        data_sources="Liikenteen anturidata (luupit, kamerat), julkinen liikennedata (Nysse)",
        data_subjects="Ei henkilötietojen käsittelyä",
        transparency_measures=(
            "Järjestelmän olemassaolosta tiedotetaan kaupungin verkkosivuilla. "
            "Ei henkilötietoihin liittyviä läpinäkyvyysvelvoitteita."
        ),
        deployment_date=date(2021, 6, 1),
        last_audit_date=date(2024, 6, 1),
        status="active",
        vendor="Siemens Mobility Oy",
        documentation_url=None,
        source_code_url=None,
    )
    db.add(traffic)

    # --- AI System 5: Social benefits pre-processing (HIGH RISK — Annex III/5) ---
    social_benefits = AISystem(
        id="650e8400-e29b-41d4-a716-446655440005",
        municipality_id=tampere.id,
        name="Toimeentulotuen automaattinen esikäsittely",
        name_en="Social Benefits Automated Pre-processing",
        name_sv="Automatisk förbehandling av utkomststöd",
        description=(
            "Järjestelmä käsittelee täydennystoimeentulotukihakemuksia automaattisesti Kelan "
            "perustoimeentulotukitietojen perusteella. Se tarkistaa hakemuksen oikeellisuuden, "
            "laskee etuuden määrän ja antaa esipäätösehdotuksen. "
            "Sosiaalityöntekijä tarkistaa kaikki esipäätökset ennen lopullista päätöstä."
        ),
        description_en=(
            "The system processes supplementary social benefit applications automatically "
            "based on Kela (Social Insurance Institution) basic benefit data. "
            "It checks application correctness, calculates the benefit amount, and gives a draft decision. "
            "A social worker reviews all draft decisions before the final decision."
        ),
        description_sv=(
            "Systemet behandlar ansökningar om kompletterande utkomststöd automatiskt "
            "baserat på FPA:s uppgifter om grundläggande utkomststöd. "
            "Det kontrollerar ansökans korrekthet, beräknar förmånsbeloppet och ger ett utkast till beslut. "
            "En socialarbetare granskar alla utkast innan det slutliga beslutet."
        ),
        provider="CGI Suomi Oy / Apotti-järjestelmä",
        purpose=(
            "Nopeuttaa toimeentulotukipäätösten käsittelyä ja varmistaa hakijoiden yhdenvertainen kohtelu "
            "lain edellyttämiä kriteereitä sovellettaessa. Tavoite on 3 päivän käsittelyaika."
        ),
        purpose_en=(
            "To speed up social benefit processing and ensure equal treatment of applicants "
            "when applying legally required criteria. Target is 3-day processing time."
        ),
        purpose_sv=(
            "Att påskynda handläggningen av utkomststödsansökningar och säkerställa likabehandling "
            "av sökande. Målet är 3 dagars handläggningstid."
        ),
        department="Hyvinvointipalvelut / Sosiaalipalvelut",
        risk_category="high",
        eu_ai_act_category="annex_iii_5",  # Essential public services — social benefits
        is_decision_making=True,
        human_oversight_description=(
            "Sosiaalityöntekijä tarkistaa KAIKKI järjestelmän esipäätösehdotukset. "
            "Automaattinen myönteinen päätös ei ole mahdollinen ilman ihmisen vahvistusta. "
            "Hylkäävät päätökset käsitellään aina sosiaalityöntekijän toimesta. "
            "Hakijalla on oikeus pyytää muutoksenhakua (SHL 45 §)."
        ),
        human_oversight_description_en=(
            "A social worker reviews ALL draft decisions from the system. "
            "Automatic positive decisions are not possible without human confirmation. "
            "Rejections are always processed by a social worker. "
            "Applicants have the right to appeal (Social Welfare Act Section 45)."
        ),
        human_oversight_description_sv=(
            "En socialarbetare granskar ALLA utkast till beslut från systemet. "
            "Automatiska positiva beslut är inte möjliga utan mänsklig bekräftelse. "
            "Avslag behandlas alltid av en socialarbetare. "
            "Sökande har rätt att överklaga (Social Welfare Act Section 45)."
        ),
        data_sources=(
            "Kela perustoimeentulotukitiedot (API), hakijan Apotti-asiakastiedot, "
            "tulotiedot (verotus), asumiskustannukset, erityistarpeet"
        ),
        data_subjects="Toimeentulotukea hakevat henkilöt ja heidän perheenjäsenensä",
        transparency_measures=(
            "Hakijalle kerrotaan hakemuksen vastaanottokirjeessä automaattisesta esikäsittelystä. "
            "Päätöskirjeessä selitetään käytetyt laskentaperusteet. "
            "Hakijalla on oikeus pyytää selvitystä (EU AI Act Art. 86, 30 pv). "
            "Järjestelmä on auditoitu ulkopuolisen tahon toimesta, raportti julkinen."
        ),
        deployment_date=date(2023, 3, 1),
        last_audit_date=date(2025, 3, 1),
        status="active",
        vendor="CGI Suomi Oy",
        documentation_url="https://www.tampere.fi/sosiaali-ja-terveys/toimeentulo/toimeentulotuki",
        source_code_url=None,
    )
    db.add(social_benefits)
    await db.flush()

    # --- FRIA assessments for high-risk systems ---
    await _create_fria_daycare(db, daycare.id, tampere.id)
    await _create_fria_building_permit(db, building_permit.id, tampere.id)
    await _create_fria_social_benefits(db, social_benefits.id, tampere.id)


async def _seed_users(db: AsyncSession) -> None:
    """Create default admin users for the demo environment.

    Args:
        db: Database session.
    """
    TAMPERE_ID = "550e8400-e29b-41d4-a716-446655440000"

    admin = User(
        id="a00e8400-e29b-41d4-a716-446655440001",
        email="admin@tampere.fi",
        password_hash=hash_password("admin2026"),
        name="Ylläpitäjä",
        role="admin",
        municipality_id=None,
        is_active=True,
    )
    db.add(admin)

    muni_admin = User(
        id="a00e8400-e29b-41d4-a716-446655440002",
        email="ai-tiimi@tampere.fi",
        password_hash=hash_password("tampere2026"),
        name="AI-tiimi",
        role="municipality_admin",
        municipality_id=TAMPERE_ID,
        is_active=True,
    )
    db.add(muni_admin)
    await db.flush()
    logger.info("Default admin users created")


async def _create_fria_daycare(
    db: AsyncSession,
    system_id: str,
    municipality_id: str,
) -> None:
    """Create FRIA for daycare placement system.

    Args:
        db: Database session.
        system_id: UUID of the daycare AI system.
        municipality_id: UUID of Tampere.
    """
    fria = FRIAAssessment(
        id="750e8400-e29b-41d4-a716-446655440001",
        ai_system_id=system_id,
        municipality_id=municipality_id,
        assessor_name="Tampereen kaupunki / Tietohallinto ja Varhaiskasvatuspalvelut",
        assessment_date=date(2025, 2, 1),
        dignity_score=2,
        freedoms_score=2,
        equality_score=3,  # Risk: algorithm may inadvertently disadvantage some families
        solidarity_score=2,
        citizens_rights_score=2,
        justice_score=2,
        digital_rights_score=2,
        child_rights_score=3,  # Children's rights — higher weight warranted
        overall_risk_level="medium",
        summary=(
            "Päivähoitojen kohdentamisjärjestelmä on kohtalaisen riskin järjestelmä. "
            "Suurin riski liittyy tasa-arvoon: pisteytyslomake voi johtaa eri asemassa olevien "
            "perheiden epätasa-arvoiseen kohteluun erityistarpeiden tai kielitaustan vuoksi. "
            "Ihmisvalvonta on vahvaa — jokainen päätös tarkistetaan virkamiehen toimesta."
        ),
        summary_en=(
            "The daycare placement system is a medium-risk system. "
            "The greatest risk relates to equality: the scoring model may inadvertently disadvantage "
            "families with special needs or language barriers. "
            "Human oversight is strong — every decision is reviewed by an official."
        ),
        summary_sv=(
            "Systemet för dagvårdsplacering är ett system med medelhög risk. "
            "Den största risken gäller jämlikhet: poängmodellen kan oavsiktligt missgynna "
            "familjer med särskilda behov eller språkbarriärer. "
            "Den mänskliga tillsynen är stark — varje beslut granskas av en tjänsteman."
        ),
        mitigation_measures=(
            "1. Puolivuosittainen tasa-arvoauditointi: varmistetaan, ettei minkään "
            "ryhmän hakemuksia hylätä suhteettomasti.\n"
            "2. Monikielinen neuvonta hakuprosessissa (fi/en/ar/so).\n"
            "3. Erityistarpeiden pisteytys tarkistettu erityispedagogin toimesta.\n"
            "4. Vuosittainen ulkoinen tarkastus (2025-03-15).\n"
            "5. Kansalaisten muutoksenhakuoikeus kirjattu päätöskirjeeseen."
        ),
        review_date=date(2026, 2, 1),
        is_published=True,
    )
    db.add(fria)


async def _create_fria_building_permit(
    db: AsyncSession,
    system_id: str,
    municipality_id: str,
) -> None:
    """Create FRIA for building permit pre-processing system.

    Args:
        db: Database session.
        system_id: UUID of the building permit AI system.
        municipality_id: UUID of Tampere.
    """
    fria = FRIAAssessment(
        id="750e8400-e29b-41d4-a716-446655440002",
        ai_system_id=system_id,
        municipality_id=municipality_id,
        assessor_name="Tampereen kaupunki / Rakennusvalvonta ja ICT",
        assessment_date=date(2024, 12, 1),
        dignity_score=1,
        freedoms_score=2,
        equality_score=2,
        solidarity_score=1,
        citizens_rights_score=2,
        justice_score=2,
        digital_rights_score=2,
        child_rights_score=1,
        overall_risk_level="low",
        summary=(
            "Rakennuslupien esikäsittelyjärjestelmä on matalan riskin järjestelmä perusoikeuksien kannalta. "
            "Järjestelmä käsittelee pääasiassa teknisiä rakennustietoja, ei henkilökohtaisia elämäntilanteita. "
            "Vahva ihmisvalvonta ja muutoksenhakuoikeus lieventävät mahdollisia riskejä."
        ),
        summary_en=(
            "The building permit pre-processing system is a low-risk system from a fundamental rights perspective. "
            "The system primarily handles technical building data, not personal life situations. "
            "Strong human oversight and right of appeal mitigate potential risks."
        ),
        summary_sv=(
            "Förbehandlingssystemet för bygglov är ett system med låg risk ur ett grundläggande rättighetsperspektiv. "
            "Systemet hanterar främst tekniska byggnadsdata, inte personliga livssituationer. "
            "Stark mänsklig tillsyn och överklaganderätt minskar potentiella risker."
        ),
        mitigation_measures=(
            "1. Rakennustarkastaja vahvistaa kaikki esikäsittelypäätökset.\n"
            "2. Hakijalla on oikeus pyytää manuaalista käsittelyä.\n"
            "3. Päätökseen liitetään selkeä muutoksenhakuohje.\n"
            "4. Järjestelmän päätöksentekologiikka dokumentoitu rakennusvalvonnan "
            "intranetissä (Art. 13 EU AI Act)."
        ),
        review_date=date(2025, 12, 1),
        is_published=True,
    )
    db.add(fria)


async def _create_fria_social_benefits(
    db: AsyncSession,
    system_id: str,
    municipality_id: str,
) -> None:
    """Create FRIA for social benefits pre-processing system.

    Args:
        db: Database session.
        system_id: UUID of the social benefits AI system.
        municipality_id: UUID of Tampere.
    """
    fria = FRIAAssessment(
        id="750e8400-e29b-41d4-a716-446655440003",
        ai_system_id=system_id,
        municipality_id=municipality_id,
        assessor_name="Tampereen kaupunki / Hyvinvointipalvelut, Tietohallinto, Tietosuoja",
        assessment_date=date(2024, 11, 1),
        dignity_score=3,  # High sensitivity — affects basic livelihood
        freedoms_score=3,
        equality_score=4,  # Significant risk: socio-economic bias in training data
        solidarity_score=2,
        citizens_rights_score=3,
        justice_score=3,
        digital_rights_score=3,
        child_rights_score=3,  # Children in benefit-receiving families
        overall_risk_level="high",
        summary=(
            "Toimeentulotuen esikäsittelyjärjestelmä on korkean riskin järjestelmä. "
            "Järjestelmä vaikuttaa suoraan ihmisten perustoimeentuloon. "
            "Suurin riski on tasa-arvo: harjoitusdatassa voi olla sosioekonominen vinouma, "
            "joka vaikuttaa eri tausta omaaviin hakijoihin eri tavoin. "
            "Lisäksi arkaluontoisuuden vuoksi järjestelmää on seurattava erittäin tarkasti. "
            "Sosiaalityöntekijän vahvistus jokaiseen päätökseen on ehdoton vaatimus."
        ),
        summary_en=(
            "The social benefits pre-processing system is a high-risk system. "
            "The system directly affects people's basic livelihood. "
            "The greatest risk is equality: training data may contain socio-economic bias "
            "that affects applicants with different backgrounds differently. "
            "Due to sensitivity, the system requires very close monitoring. "
            "Social worker confirmation for every decision is an absolute requirement."
        ),
        summary_sv=(
            "Förbehandlingssystemet för utkomststöd är ett högrisk-system. "
            "Systemet påverkar direkt människors grundläggande utkomst. "
            "Den största risken är jämlikhet: träningsdata kan innehålla socioekonomisk bias "
            "som påverkar sökande med olika bakgrunder på olika sätt. "
            "På grund av känsligheten kräver systemet mycket noggrann övervakning. "
            "Socialarbetares bekräftelse för varje beslut är ett absolut krav."
        ),
        mitigation_measures=(
            "1. Kuukausittainen bias-seuranta: tarkistetaan, onko jokin hakijaryhmä "
            "epäsuotuisassa asemassa (sukupuoli, äidinkieli, asuinalue).\n"
            "2. Sosiaalityöntekijä tarkistaa KAIKKI esipäätökset — ei poikkeuksia.\n"
            "3. Hylkäävät päätökset käsitellään aina sosiaalityöntekijän toimesta.\n"
            "4. Hakijalle lähetetään aina kirjallinen päätös perusteluineen.\n"
            "5. EU AI Act Art. 86 -velvoite: selvitys 30 pv kuluessa pyynnöstä.\n"
            "6. Ulkoinen algoritmiauditointi vuosittain, raportti julkaistaan.\n"
            "7. Henkilöstökoulutus harvinaisista ja erityistä harkintaa vaativista tapauksista.\n"
            "8. Tietosuojavastaava osallistuu puolivuosittaiseen järjestelmäkatselmukseen."
        ),
        review_date=date(2025, 11, 1),
        is_published=True,
    )
    db.add(fria)
