"""Complete 33 Telangana Districts and their Mandals mapping."""

TELANGANA_DISTRICTS_MANDALS: dict[str, list[str]] = {
    "Adilabad": [
        "Adilabad Rural", "Adilabad Urban", "Bazarhathnoor", "Bela", "Boath",
        "Gadiguda", "Gudihathnoor", "Ichoda", "Indervelly", "Jainad",
        "Mavala", "Narnoor", "Neradigonda", "Sirikonda", "Talamadugu",
        "Tamsi", "Utnoor", "Bheempur",
    ],
    "Bhadradri Kothagudem": [
        "Allapalli", "Annapureddipalli", "Aswaraopeta", "Aswapuram", "Bhadrachalam",
        "Burgampahad", "Chandrugonda", "Cherla", "Chunchupalli", "Dammapeta",
        "Dummugudem", "Gundala", "Julurpad", "Karakagudem", "Kothagudem",
        "Laxmidevipalli", "Manuguru", "Mulakalapalli", "Palvancha", "Pinapaka",
        "Sujathanagar", "Tekulapalli", "Yellandu",
    ],
    "Hanumakonda": [
        "Atmakur", "Bheemadevarpalli", "Damera", "Dharmasagar", "Elkathurthi",
        "Hanumakonda", "Hasanparthy", "Inavolu", "Kamalapur", "Khazipet",
        "Nadikuda", "Parkal", "Shayampet", "Velair",
    ],
    "Hyderabad": [
        "Amberpet", "Ameerpet", "Asifnagar", "Bahadurpura", "Bandlaguda",
        "Charminar", "Golconda", "Himayathnagar", "Khairatabad", "Marredpally",
        "Musheerabad", "Nampally", "Saidabad", "Secunderabad", "Shaikpet",
        "Tirumalagiri",
    ],
    "Jagtial": [
        "Beerpur", "Buggaram", "Dharmapuri", "Gollapalli", "Ibrahimpatnam",
        "Jagtial", "Jagtial Rural", "Kathlapur", "Kodimial", "Korutla",
        "Mallapur", "Mallial", "Medipalli", "Metpally", "Pegadapalli",
        "Raikal", "Sarangapur", "Velgatoor",
    ],
    "Jangaon": [
        "Bachannapet", "Chilpur", "Devaruppula", "Ghanpur Station", "Jangaon",
        "Kodakandla", "Lingalaghanpur", "Narmetta", "Palakurthi", "Raghunathpalli",
        "Tharigoppula", "Zaffergadh",
    ],
    "Jayashankar Bhupalpally": [
        "Bhupalpally", "Chityal", "Ghanpur Mulug", "Kataram", "Mahadevpur",
        "Malharrao", "Mogullapalli", "Mutharam Mahadevpur", "Palimela", "Regonda",
        "Tekumatla",
    ],
    "Jogulamba Gadwal": [
        "Alampur", "Dharoor", "Gadwal", "Gattu", "Ieeja",
        "Itikyal", "Kaloor Timmanadoddi", "Maldakal", "Manopad", "Rajoli",
        "Undavelly", "Waddepally",
    ],
    "Kamareddy": [
        "Banswada", "Bhiknoor", "Bibipet", "Bichkunda", "Birkoor",
        "Domakonda", "Gandhari", "Jukkal", "Kamareddy", "Lingampet",
        "Machareddy", "Madnoor", "Nagireddypet", "Nasrullabad", "Nizamsagar",
        "Pedda Kodapgal", "Pitlam", "Rajampet", "Ramareddy", "Sadashivanagar",
        "Tadwai", "Yellareddy",
    ],
    "Karimnagar": [
        "Chigurumamidi", "Choppadandi", "Ellandakunta", "Gangadhara", "Ganneruvaram",
        "Huzurabad", "Jammikunta", "Karimnagar", "Karimnagar Rural", "Kothapally",
        "Manakondur", "Ramadugu", "Saidapur", "Shankarapatnam", "Thimmapur",
        "Veenavanka",
    ],
    "Khammam": [
        "Bonakal", "Chinthakani", "Enkoor", "Kalloor", "Kamepalli",
        "Khammam Rural", "Khammam Urban", "Konijerla", "Kusumanchi", "Madhira",
        "Mudigonda", "Nelakondapalli", "Penuballi", "Raghunathapalem", "Sathupalli",
        "Singareni", "Tallada", "Thirumalayapalem", "Vemsoor", "Wyra",
        "Yerrupalem",
    ],
    "Kumuram Bheem Asifabad": [
        "Asifabad", "Bejjur", "Chintalamanepally", "Dahegaon", "Jainoor",
        "Kagaznagar", "Kerameri", "Kouthala", "Lingapur", "Penchikalpet",
        "Rebbena", "Sirpur T", "Sirpur U", "Tiryani", "Wankidi",
    ],
    "Mahabubabad": [
        "Bayyaram", "Chinnagudur", "Danthalapally", "Dornakal", "Gangaram",
        "Garla", "Gudur", "Kesamudram", "Kothaguda", "Kuravi",
        "Mahabubabad", "Maripeda", "Narsimhulapet", "Nellikudur", "Peddavangara",
        "Thorrur",
    ],
    "Mahabubnagar": [
        "Addakal", "Balanagar", "Bhoothpur", "Chinnachintakunta", "Devarakadra",
        "Gandeed", "Hanwada", "Jadcherla", "Koilkonda", "Mahabubnagar Rural",
        "Mahabubnagar Urban", "Midjil", "Mohammadabad", "Moosapet", "Nawabpet",
        "Rajapur",
    ],
    "Mancherial": [
        "Bellampally", "Bheemaram", "Bheemini", "Chennur", "Dandepally",
        "Hajipur", "Jaipur", "Jannaram", "Kannepally", "Kasipet",
        "Kotapally", "Luxettipet", "Mancherial", "Mandamarri", "Naspur",
        "Nennal", "Tandur", "Vemanpally",
    ],
    "Medak": [
        "Alladurg", "Chegunta", "Chilipched", "Havelighanpur", "Kowdipally",
        "Kulcharam", "Manoharabad", "Masaipet", "Medak", "Narsapur",
        "Narsingi", "Nizampet", "Papannapet", "Ramayampet", "Regode",
        "Shankarampet A", "Shankarampet R", "Shivampet", "Tekmal", "Toopran",
        "Yeldurthy",
    ],
    "Medchal-Malkajgiri": [
        "Alwal", "Bachupally", "Balanagar", "Dundigal Gandimaisamma", "Ghatkesar",
        "Kapra", "Keesara", "Kukatpally", "Malkajgiri", "Medchal",
        "Medipally", "Muduchinthalapally", "Quthbullapur", "Shamirpet", "Uppal",
    ],
    "Mulugu": [
        "Eturnagaram", "Govindaraopet", "Kannaigudem", "Mangapet", "Mulugu",
        "Sammakka Sarakka Tadwai", "Venkatapur", "Venkatapuram", "Wazeedu",
    ],
    "Nagarkurnool": [
        "Achampet", "Amrabad", "Balmoor", "Bijinapally", "Charakonda",
        "Kalwakurthy", "Kodair", "Kollapur", "Lingal", "Nagarkurnool",
        "Padara", "Peddakothapally", "Pentlavelli", "Tadoor", "Telkapally",
        "Thimmajipet", "Uppununthala", "Urkonda", "Vangoor", "Veldanda",
    ],
    "Nalgonda": [
        "Adavidevulapally", "Anumula Haliya", "Chandampet", "Chandur", "Chinthapally",
        "Chityal", "Damaracherla", "Devarakonda", "Gundlapally Dindi", "Gurrampode",
        "Kanagal", "Kattangoor", "Kethepally", "Kondamallepally", "Madugulapally",
        "Marriguda", "Miryalaguda", "Munugode", "Nakrekal", "Nalgonda",
        "Nampally", "Narketpally", "Neredugommu", "Nidamanoor", "PA Pally",
        "Peddavoora", "Shaligouraram", "Thipparthy", "Tirumalagiri Sagar", "Vemulapally",
    ],
    "Narayanpet": [
        "Damaragidda", "Dhanwada", "Kosgi", "Krishna", "Maddur",
        "Maganoor", "Makthal", "Marikal", "Narayanpet", "Narva",
        "Utkoor",
    ],
    "Nirmal": [
        "Basar", "Bhainsa", "Dasturabad", "Dilawarpur", "Kaddampeddur",
        "Khanapur", "Kubeer", "Kuntala", "Laxmanchanda", "Lokeswaram",
        "Mamda", "Mudhole", "Narsapur G", "Nirmal", "Nirmal Rural",
        "Pembi", "Sarangapur", "Soan", "Tanoor",
    ],
    "Nizamabad": [
        "Armoor", "Balkonda", "Bheemgal", "Bodhan", "Chandoor",
        "Dichpally", "Dharpally", "Indalwai", "Jakranpally", "Kammarpally",
        "Kotgiri", "Makloor", "Mendora", "Morthad", "Mosra",
        "Mupkal", "Nandipet", "Navipet", "Nizamabad North", "Nizamabad Rural",
        "Nizamabad South", "Renjal", "Rudrur", "Sirkonda", "Varni",
        "Velpur", "Yedapally", "Yergatla",
    ],
    "Peddapalli": [
        "Anthergaon", "Dharmaram", "Eligaid", "Julapally", "Kamanpur",
        "Manthani", "Mutharam Manthani", "Odela", "Palakurthy", "Peddapalli",
        "Ramagundam", "Ramagiri", "Srirampur", "Sulthanabad",
    ],
    "Rajanna Sircilla": [
        "Boinpally", "Chandurthi", "Ellanthakunta", "Gambhiraopet", "Illanthakunta",
        "Konaraopet", "Mustabad", "Rudrangi", "Sircilla", "Thangallapally",
        "Veernapally", "Vemulawada", "Vemulawada Rural", "Yellareddypet",
    ],
    "Rangareddy": [
        "Abdullapurmet", "Amangal", "Balapur", "Chevella", "Chowdergudem",
        "Farooqnagar", "Gandipet", "Hayathnagar", "Ibrahimpatnam", "Kadthal",
        "Kandukur", "Keshampet", "Kondurg", "Kothur", "Madgul",
        "Maheshwaram", "Manchal", "Moinabad", "Nandigama", "Rajendranagar",
        "Saroornagar", "Serilingampally", "Shabad", "Shamshabad", "Shankarpally",
        "Talakondapally", "Yacharam",
    ],
    "Sangareddy": [
        "Ameenpur", "Andole", "Gummadidala", "Hathnoora", "Jharasangam",
        "Jinnaram", "Kalher", "Kandi", "Kangti", "Kohir",
        "Kondapur", "Manoor", "Mogudampally", "Munipally", "Nagalgidda",
        "Narayankhed", "Nyalkal", "Patancheru", "Pulkal", "Raikode",
        "Ramachandrapuram", "Sadashivpet", "Sangareddy", "Sirgapoor", "Vatpally",
        "Zahirabad",
    ],
    "Siddipet": [
        "Akkannapet", "Bejjanki", "Cherial", "Chinnakodur", "Doultabad",
        "Dubbak", "Gajwel", "Husnabad", "Jagdevpur", "Koheda",
        "Komuravelli", "Kondapak", "Maddur", "Markook", "Mirdoddi",
        "Mulugu", "Nangnoor", "Narayanaraopet", "Raipole", "Siddipet Rural",
        "Siddipet Urban", "Thoguta", "Wargal",
    ],
    "Suryapet": [
        "Ananthagiri", "Atmakur S", "Chilkur", "Chinthalapalem", "Chivvemla",
        "Garidepally", "Huzurnagar", "Jajireddygudem", "Kodad", "Maddiral",
        "Mattampally", "Mellacheruvu", "Mothey", "Munagala", "Nadigudem",
        "Nagaram", "Neredcherla", "Noothankal", "Palakeedu", "Penpahad",
        "Suryapet", "Thirumalagiri", "Thungathurthy",
    ],
    "Vikarabad": [
        "Bantwaram", "Basheerabad", "Bommaraspet", "Dharur", "Doma",
        "Doulthabad", "Kodangal", "Kotepally", "Kulkacharla", "Marpally",
        "Mominpet", "Nawabpet", "Pargi", "Peddemul", "Pudur",
        "Tandur", "Vikarabad", "Yelal",
    ],
    "Wanaparthy": [
        "Amarchinta", "Atmakur", "Chinnambavi", "Ghanpur", "Gopalpet",
        "Kothakota", "Madanapur", "Pangal", "Pebbair", "Peddamandadi",
        "Revally", "Srirangapur", "Veepangandla", "Wanaparthy",
    ],
    "Warangal": [
        "Chennaraopet", "Duggondi", "Geesugonda", "Khanapur", "Khila Warangal",
        "Nallabelly", "Narsampet", "Nekkonda", "Parvathagiri", "Raiparthy",
        "Sangem", "Warangal", "Wardhannapet",
    ],
    "Yadadri Bhuvanagiri": [
        "Addagudur", "Alair", "Atmakur M", "Bhongir", "Bibinagar",
        "Bommalaramaram", "Choutuppal", "Gundala", "Motakondur", "Mothkur",
        "Narayanpur", "Pochampally", "Rajapet", "Ramannapet", "Turkapally",
        "Valigonda", "Yadagirigutta",
    ],
}


def find_district_mandal_from_text(text: str | None) -> tuple[str | None, str | None]:
    """Best-effort exact match of a Telangana mandal and district from a real address string."""
    if not text:
        return None, None
    low = text.lower()
    for district, mandals in TELANGANA_DISTRICTS_MANDALS.items():
        for mandal in mandals:
            if f"{mandal.lower()} mandal" in low or f", {mandal.lower()}," in low or f" {mandal.lower()}, telangana" in low:
                return district, mandal
    for district, mandals in TELANGANA_DISTRICTS_MANDALS.items():
        for mandal in mandals:
            if mandal.lower() in low and ("telangana" in low or district.lower() in low):
                return district, mandal
    return None, None


# Accurate locality/ward data by Mandal (focusing on Ghatkesar Mandal under Medchal-Malkajgiri)
MANDAL_LOCALITIES: dict[str, list[str]] = {
    "Ghatkesar": [
        "Ghatkesar Town",
        "Swarnagiri Colony",
        "Annojiguda",
        "Pocharam",
        "Narapally",
        "Yamnampet",
        "Edulabad",
        "Aushapur",
        "Korremula",
        "Kondapur (Ghatkesar)",
        "Chowdariguda",
        "Jodimetla",
        "Kachivanisingaram",
        "Madharam",
        "Marpallyguda",
        "Pratapsingaram",
        "Venkatapur",
        "Bharath Nagar",
        "Balaji Nagar",
    ],
    "Uppal": [
        "Uppal Main",
        "Habsiguda",
        "Nacharam",
        "Ramanthapur",
        "Chilkanagar",
        "Boduppal",
    ],
    "Medipally": [
        "Peerzadiguda",
        "Medipally",
        "Boduppal East",
        "Chengicherla",
        "Parvathapur",
    ],
    "Malkajgiri": [
        "Malkajgiri",
        "Safilguda",
        "Neredmet",
        "Moula Ali",
        "East Anandbagh",
    ],
    "Kukatpally": [
        "Kukatpally",
        "KPHB Colony",
        "Moosapet",
        "Balanagar",
        "Pragathi Nagar",
    ],
}
