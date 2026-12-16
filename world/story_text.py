"""Dutch chapter journal, unlock banners and dialogue for the story route."""

ORDER = (
    'reijer', 'lanterns', 'grove', 'taro', 'crossing', 'beacon', 'frost',
    'moonwake', 'gardens', 'ember', 'cave', 'sky', 'sky:haven', 'sky:temple',
    'sky:marsh', 'starfall', 'rift', 'archive', 'echo',
)

TITLES = {
    'reijer': 'De gebroken kruik',
    'lanterns': 'Mira’s lichtspoor',
    'grove': 'De stem in het hout',
    'taro': 'Vijf fluiters',
    'crossing': 'De laatste overtocht',
    'beacon': 'Het mistbaken',
    'frost': 'Een vraag onder het ijs',
    'moonwake': 'Het lied van de rivier',
    'gardens': 'De slag van het rad',
    'ember': 'Twee handvatten',
    'cave': 'De onderste naam',
    'sky': 'De vleugel van Ruben',
    'sky:haven': 'Boven de veerboot',
    'sky:temple': 'Op de warme wind',
    'sky:marsh': 'Klokken onder water',
    'starfall': 'De sterrenpost',
    'rift': 'Wie luistert naar Nahl?',
    'archive': 'Het Verdronken Archief',
    'echo': 'De eed van Aren',
    'done': 'Samen naar huis',
}

TEXT = {
    'reijer': (
        'In Haven klinkt al dagen een zacht gebons uit het bos. Sinds de kruik van Nahl brak, '
        'missen mensen hier vertrouwde stemmen. Vraag Reijer waarom hij bij elk geluid even stil blijft staan.'
    ),
    'lanterns': (
        'In de wachtpaal sneed Mira drie tekens voor haar broertje. Zo vond hij zelfs in de mist de weg naar huis. '
        'Lees de tekens en ontsteek eerst het rietlicht, dan het daklicht en tot slot het vleugellicht.'
    ),
    'grove': (
        'Nu Mira’s lichten weer branden, zie je aan de bosrand de takken trillen op het ritme van het bonzen. '
        'Bevrijd de Hoeder van het Fluisterbos en wek bij het heiligdom de eerste echo van Nahl.'
    ),
    'taro': (
        'Je hebt Nahl horen fluisteren. Naoufal zou alles geven om de vijf geesten weer te horen die onder de steiger '
        'meefloten op het ritme van zijn zaag. Breng hem vijf druppels essentie.'
    ),
    'crossing': (
        'Het gefluit onder de steiger herinnert Naoufal aan zijn zus Mira. Vraag Reijer waarom er in het veerboek '
        'bij haar laatste overtocht “leeg” staat. In het wrak van de boot ligt het bewijs.'
    ),
    'beacon': (
        'Zeven mensen kwamen dankzij Mira thuis. Nu wacht er in de mist weer iemand op een teken van de wal. '
        'Lees het bakenlogboek en speel beide seinen op de drie klokken om de postboot van Ise binnen te loodsen.'
    ),
    'frost': (
        '“Thuis” staat er op de eerste envelop die Ise uit haar tas haalt. In de verte kaatst het woord terug over het meer. '
        'Bevrijd de wachter van Mirrorwater en wek de tweede echo onder het ijs.'
    ),
    'moonwake': (
        'Wie stelde Nahl die vraag onder het ijs? Reijer hoort aan de rivier een lied dat Nahl vaak floot. '
        'Vraag hem naar de maanschelp en volg het lied langs drie torens om een walvismoeder met haar kalf te herenigen.'
    ),
    'gardens': (
        'Het kalf geeft antwoord en de rivier zingt weer. Alleen in de Soravallei staat het waterrad van Nima nog stil. '
        'Zoek haar op de markt, geef de vier bloemen water en kijk achter de waterval.'
    ),
    'ember': (
        'Om de acht tellen hoor je de tik van de korte schoep die Nima’s vader maakte. In de verte bonst iets terug. '
        'Bevrijd de wachter bij Cinder Gate en zoek in de as naar de derde echo van Nahl.'
    ),
    'cave': (
        'De kruik in de as had twee handvatten. Waarom droeg Nahl hem dan al die jaren alleen? '
        'Misschien staat de naam van zijn reisgenoot tussen de honderd namen op de wand van de grot.'
    ),
    'sky': (
        'Onderaan de rotswand staat de naam van Nahl. De wind strijkt langs de letters en draagt de klank omhoog. '
        'Zoek Ruben bij de Tempel van de Laatste Wind en leer vliegen met zijn Silkwing.'
    ),
    'sky:haven': (
        'Vanuit de lucht zie je hoe ver Mira’s lichten reiken. Volg de rivier en vlieg op tijd door de twaalf poorten '
        'van Haven Sweep. Zelfs hierboven klinkt de veerbel nog helder.'
    ),
    'sky:temple': (
        'De wind boven Haven voert de klank van de veerbel mee naar de hoge heiligdommen. '
        'Laat je op de warme lucht omhoog tillen en haal op tijd de elf poorten van Temple Traverse.'
    ),
    'sky:marsh': (
        'Hoog boven de tempel hoor je een veel diepere klok uit het westen. '
        'Vlieg op tijd door de elf poorten van Marsh Lanterns en kijk waar de lichten van het moeras in het water verdwijnen.'
    ),
    'starfall': (
        'De lichten boven het moeras lijken wel sterren. Bij de koperen maan wacht Ise met de brief voor Reijer. '
        'Ontsteek de drie sterren, roep Lio en vang vijf vallende sterren om de brief thuis te brengen.'
    ),
    'rift': (
        'De brief heeft zijn weg gevonden. Ook Nahl wacht al jaren tot iemand hem hoort. '
        'Neem de drie echo’s mee naar de kloof en bevrijd hem met het lied bij de witte luistersteen of in de strijd.'
    ),
    'archive': (
        'Nahl noemt eindelijk de man die naast hem liep. Vraag Reijer naar de klokken onder het moeras. '
        'Wek ze alle drie, versla de Klokkenwachter en lees aan de westelijke lessenaar wat Aren ooit beloofde.'
    ),
    'echo': (
        'Aren zwoer te waken tot de laatste stem gehoord was. Zijn eed houdt hem nog altijd bij de Sterrenwacht. '
        'Betreed de Echokring alleen en doorsta vier golven om de Echowachter te bevrijden.'
    ),
    'done': (
        'Bij de pomp in Haven vullen Nahl en Aren een nieuwe kruik. Elk pakt een handvat. '
        'Als Aren onderweg naar woorden zoekt, vertraagt Nahl zijn pas en zegt zachtjes “Vertel maar, ik heb tijd.”'
    ),
}

LEADS = {
    'reijer': 'Het bonzen is terug. Zoek Reijer in Haven.',
    'lanterns': 'Lees bij de ingang van Haven de tekens die Mira achterliet.',
    'grove': 'Voorbij de drie lichten bonst een scherf in het Fluisterbos.',
    'taro': 'Naoufal mist het gefluit onder de steiger. Vraag hem ernaar.',
    'crossing': 'Wie zat er in Mira’s laatste veerboot? Vraag Reijer om het veerboek.',
    'beacon': 'Een postboot wacht in de mist. Lees het bakenlogboek.',
    'frost': 'Onder het ijs van Mirrorwater wacht de tweede echo.',
    'moonwake': 'Reijer herkent het lied van de rivier. Zoek hem in Haven.',
    'gardens': 'Nima wacht op de markt in de Soravallei. Haar rad staat stil.',
    'ember': 'Volg het bonzen naar de laatste scherf bij Cinder Gate.',
    'cave': 'Voor wie was het tweede handvat? Lees de namen in de grot.',
    'sky': 'Zoek Ruben bij de windtempel en leer zijn vleugel kennen.',
    'sky:haven': 'Vlieg vanaf het platform boven Haven langs de rivier.',
    'sky:temple': 'Volg de warme wind door de poorten bij de tempel.',
    'sky:marsh': 'Vlieg naar het westen. Onder het moeras klinkt een klok.',
    'starfall': 'Ise wacht bij de koperen maan met een brief voor Reijer.',
    'rift': 'Nahl is zijn naam vergeten. Ga naar de kloof en help hem.',
    'archive': 'Vraag Reijer wat er onder het moeras begraven ligt.',
    'echo': 'Ga naar de Sterrenwacht en bevrijd Aren in de Echokring.',
    'done': 'De wacht is voorbij. Nahl en Aren zijn weer thuis.',
}

OPENING = (
    'Nahl bleef tot iedereen was uitgepraat. Ons verdriet sloot hij op in een kruik. '
    'Toen die brak, raakten we zijn stem kwijt. Wijs hem de weg naar huis. Ken je Mira’s tekens op de wachtpaal nog?'
)
NAHL = (
    'Nahl… Zo klinkt mijn naam dus. Weet je voor wie het tweede handvat was? Voor Aren. '
    'Toen de kruik brak, bleef hij achter om de stemmen te bewaken. Vraag Reijer naar de klokken onder het moeras.'
)
ARCHIVE_END = (
    'Op het laatste blad staat een eed in het handschrift van Aren. '
    '“Ik blijf op wacht tot de laatste stem is gehoord.” Onder zijn naam staat een kaartje van de Echokring bij de Sterrenwacht.'
)
AREN = (
    'Ik ben Aren, de Echowachter. Elke nacht tel ik de stemmen. Elke nacht kom ik er één tekort. '
    'Blijf je bij me tot de laatste echo is weggestorven?'
)
ENDING = (
    'Ik was mijn eigen stem vergeten mee te tellen. Jij bleef tot ik was uitgesproken. '
    'Hoor je dat fluiten? Daar is Nahl. Ik heb hem zoveel te vertellen op weg naar huis.'
)
