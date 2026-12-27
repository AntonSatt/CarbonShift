"""Which electricity grid each cloud region draws from.

Zone codes follow Electricity Maps. AWS and Google follow the region table of the
Green Software Foundation (https://github.com/Green-Software-Foundation/real-time-cloud).
Azure is completed by hand, since that table lacks several regions and places westus
in Washington instead of California.

Regions without any public prices are left out, since nothing can be bought there yet.
"""

REGION_ZONES: dict[str, dict[str, str]] = {
    "aws": {
        "af-south-1": "ZA",  # Africa (Cape Town)
        "ap-east-1": "HK",  # Asia Pacific (Hong Kong)
        "ap-northeast-1": "JP-TK",  # Asia Pacific (Tokyo)
        "ap-northeast-2": "KR",  # Asia Pacific (Seoul)
        "ap-northeast-3": "JP-KN",  # Asia Pacific (Osaka)
        "ap-south-1": "IN-WE",  # Asia Pacific (Mumbai)
        "ap-south-2": "IN-SO",  # Asia Pacific (Hyderabad)
        "ap-southeast-1": "SG",  # Asia Pacific (Singapore)
        "ap-southeast-2": "AU-NSW",  # Asia Pacific (Sydney)
        "ap-southeast-3": "ID",  # Asia Pacific (Jakarta)
        "ap-southeast-4": "AU-VIC",  # Asia Pacific (Melbourne)
        "ap-southeast-5": "MY-WM",  # Asia Pacific (Malaysia)
        "ap-southeast-6": "NZ",  # Asia Pacific (New Zealand)
        "ap-southeast-7": "TH",  # Asia Pacific (Bangkok)
        "ca-central-1": "CA-QC",  # Canada (Central)
        "ca-west-1": "CA-AB",  # Canada West (Calgary)
        "eu-central-1": "DE",  # Europe (Frankfurt)
        "eu-central-2": "CH",  # Europe (Zurich)
        "eu-north-1": "SE-SE3",  # Europe (Stockholm)
        "eu-south-1": "IT-NO",  # Europe (Milan)
        "eu-south-2": "ES",  # Europe (Spain)
        "eu-west-1": "IE",  # Europe (Ireland)
        "eu-west-2": "GB",  # Europe (London)
        "eu-west-3": "FR",  # Europe (Paris)
        "il-central-1": "IL",  # Israel (Tel Aviv)
        "me-central-1": "AE",  # Middle East (UAE)
        "me-south-1": "BH",  # Middle East (Bahrain)
        "sa-east-1": "BR-CS",  # South America (São Paulo)
        "us-east-1": "US-MIDA-PJM",  # US East (N. Virginia)
        "us-east-2": "US-MIDA-PJM",  # US East (Ohio)
        "us-west-1": "US-CAL-CISO",  # US West (N. California)
        "us-west-2": "US-NW-BPAT",  # US West (Oregon)
    },
    "gcp": {
        "africa-south1": "ZA",  # Johannesburg
        "asia-east1": "TW",  # Taiwan
        "asia-east2": "HK",  # Hong Kong
        "asia-northeast1": "JP-TK",  # Tokyo
        "asia-northeast2": "JP-KN",  # Osaka
        "asia-northeast3": "KR",  # Seoul
        "asia-south1": "IN-WE",  # Mumbai
        "asia-south2": "IN-NO",  # Delhi
        "asia-southeast1": "SG",  # Singapore
        "asia-southeast2": "ID",  # Jakarta
        "asia-southeast3": "TH",  # Bangkok
        "australia-southeast1": "AU-NSW",  # Sydney
        "australia-southeast2": "AU-VIC",  # Melbourne
        "europe-central2": "PL",  # Warsaw
        "europe-north1": "FI",  # Finland
        "europe-north2": "SE-SE3",  # Stockholm
        "europe-southwest1": "ES",  # Madrid
        "europe-west1": "BE",  # Belgium
        "europe-west10": "DE",  # Berlin
        "europe-west12": "IT-NO",  # Turin
        "europe-west2": "GB",  # London
        "europe-west3": "DE",  # Frankfurt
        "europe-west4": "NL",  # Eemshaven
        "europe-west6": "CH",  # Zürich
        "europe-west8": "IT-NO",  # Milan
        "europe-west9": "FR",  # Paris
        "me-central1": "QA",  # Doha
        "me-central2": "SA",  # Dammam
        "me-west1": "IL",  # Tel Aviv
        "northamerica-northeast1": "CA-QC",  # Montréal
        "northamerica-northeast2": "CA-ON",  # Toronto
        "northamerica-south1": "MX",  # Mexico
        "southamerica-east1": "BR-CS",  # São Paulo
        "southamerica-west1": "CL-SEN",  # Santiago
        "us-central1": "US-MIDW-MISO",  # Iowa
        "us-east1": "US-CAR-SC",  # South Carolina
        "us-east4": "US-MIDA-PJM",  # Northern Virginia
        "us-east5": "US-MIDA-PJM",  # Columbus
        "us-south1": "US-TEX-ERCO",  # Dallas
        "us-west1": "US-NW-BPAT",  # Oregon
        "us-west2": "US-CAL-CISO",  # Los Angeles
        "us-west3": "US-NW-PACE",  # Salt Lake City
        "us-west4": "US-NW-NEVP",  # Las Vegas
    },
    "azure": {
        "australiaeast": "AU-NSW",  # Sydney
        "australiasoutheast": "AU-VIC",  # Australia Southeast
        "austriaeast": "AT",  # Austria East
        "brazilsouth": "BR-CS",  # Brazil
        "canadacentral": "CA-ON",  # Toronto
        "centralindia": "IN-WE",  # Pune
        "centralus": "US-MIDW-MISO",  # Iowa
        "denmarkeast": "DK-DK2",  # Denmark
        "eastasia": "HK",  # Hong Kong
        "eastus": "US-MIDA-PJM",  # Virginia
        "eastus2": "US-MIDA-PJM",  # Virginia
        "eastus3": "US-SE-SOCO",  # Georgia
        "francecentral": "FR",  # Paris
        "germanywestcentral": "DE",  # Frankfurt
        "indiasouthcentral": "IN-SO",  # India South Central
        "italynorth": "IT-NO",  # Italy North
        "japaneast": "JP-TK",  # Tokyo
        "mexicocentral": "MX",  # Mexico Central
        "newzealandnorth": "NZ",  # New Zealand
        "northcentralus": "US-MIDA-PJM",  # Illinois
        "northeurope": "IE",  # Ireland
        "norwayeast": "NO-NO1",  # Oslo
        "polandcentral": "PL",  # Poland Central
        "southcentralus": "US-TEX-ERCO",  # Texas
        "southeastasia": "SG",  # Singapore
        "spaincentral": "ES",  # Spain Central
        "swedencentral": "SE-SE3",  # Gävle
        "switzerlandnorth": "CH",  # Zurich
        "taiwannorth": "TW",  # Taiwan
        "uksouth": "GB",  # London
        "westcentralus": "US-NW-WACM",  # Wyoming
        "westeurope": "NL",  # Netherlands
        "westus": "US-CAL-CISO",  # California
        "westus2": "US-NW-BPAT",  # Washington
        "westus3": "US-SW-AZPS",  # Arizona
    },
    "scaleway": {
        "fr-par": "FR",  # Paris
        "it-mil": "IT-NO",  # Milan
        "nl-ams": "NL",  # Amsterdam
        "pl-waw": "PL",  # Warsaw
    },
    "ovhcloud": {
        "BHS": "CA-QC",  # Beauharnois
        "DE": "DE",  # Limburg
        "GRA": "FR",  # Gravelines
        "MIL": "IT-NO",  # Milan
        "PAR": "FR",  # Paris
        "RBX": "FR",  # Roubaix
        "SBG": "FR",  # Strasbourg
        "UK": "GB",  # London
        "WAW": "PL",  # Warsaw
    },
}

# Where the parent company is based. It decides which government can demand data,
# wherever the servers are.
OWNER_COUNTRY = {
    "aws": "US",
    "gcp": "US",
    "azure": "US",
    "scaleway": "FR",
    "ovhcloud": "FR",
}
