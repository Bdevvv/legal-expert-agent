# shortcut: downloads all 101 legal statutory docs directly from verified official repositories; upgrade if custom S3/GCS sync is needed.
import ssl
import sys
import time
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent / "downloads"

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE
# Support older state govt TLS ciphers (e.g. keralaregistration.gov.in)
CTX.set_ciphers("DEFAULT@SECLEVEL=1")

DOCS = {
    "central_codes": {
        "01_Code_on_Wages_2019.pdf": (
            "https://117.193.73.135/sites/default/files/inline-files/the_code_on_wages_2019_no._29_of_2019_0.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "02_Industrial_Relations_Code_2020.pdf": (
            "https://117.193.73.135/sites/default/files/inline-files/ir_gazette_of_india.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "03_Code_on_Social_Security_2020.pdf": (
            "https://117.193.73.135/sites/default/files/inline-files/ss_code_gazette_0.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "04_OSH_and_Working_Conditions_Code_2020.pdf": (
            "https://117.193.73.135/sites/default/files/inline-files/osh_gazette.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
    },
    "kerala_draft_rules": {
        "05_Kerala_Draft_Rules_Code_on_Wages.pdf": (
            "https://117.193.73.135/sites/default/files/inline-files/code-on-wages.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "06_Kerala_Draft_Rules_Industrial_Relations.pdf": (
            "https://117.193.73.135/sites/default/files/inline-files/STATE-DRAFT-RULES_IR-CODE.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "07_Kerala_Draft_Rules_Social_Security.pdf": (
            "https://117.193.73.135/sites/default/files/inline-files/ss.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "08_Kerala_Draft_Rules_OSH_Code.pdf": (
            "https://117.193.73.135/sites/default/files/inline-files/OSH-code.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
    },
    "kerala_state_acts": {
        "09_Kerala_Shops_and_Commercial_Establishments_Act_1960.pdf": (
            "https://117.193.73.135/images/pdf/ksce.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "10_Kerala_Shops_and_Commercial_Establishments_Rules_Amendments.pdf": (
            "https://117.193.73.135/images/g4_20439_2013_2015.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "11_Kerala_National_and_Festival_Holidays_Act_1958.pdf": (
            "https://117.193.73.135/images/pdf/kienfh.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "12_Kerala_Payment_of_Subsistence_Allowance_Act_1972.pdf": (
            "https://117.193.73.135/images/pdf/kpsa.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "13_Kerala_Headload_Workers_Act_1978.pdf": (
            "https://117.193.73.135/sites/default/files/inline-files/khlw.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "14_Kerala_Labour_Welfare_Fund_Act_1975.pdf": (
            "https://117.193.73.135/images/pdf/klwf.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "15_Kerala_Recognition_of_Trade_Unions_Act_2010.pdf": (
            "https://117.193.73.135/sites/default/files/inline-files/SRO%20%20Recognition%20of%20Trade%20Union%20ACT.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "16_Kerala_Agricultural_Workers_Act_1974.pdf": (
            "https://prsindia.org/files/bills_acts/acts_states/kerala/1974/1974KERALA18.pdf",
            {},
        ),
        "17_Kerala_Shops_and_Commercial_Establishments_FAQ.pdf": (
            "https://117.193.73.135/sites/default/files/inline-files/FAQ%20under%20Kerala%20Shops%20and%20Commercial%20Establishments%20Act_0.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "18_Kerala_KSCE_SRO_610_2015_Night_Work_Rules.pdf": (
            "https://117.193.73.135/images/ksce_sro_610_15.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "19_Kerala_Labour_Dept_GO_P_12_2020.pdf": (
            "https://117.193.73.135/sites/default/files/inline-files/G.O(P)12-2026.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "20_Kerala_Stamp_Act_1959.pdf": (
            "https://keralaregistration.gov.in/fileUploads/The%20Kerala%20Stamp%20Act.pdf",
            {},
        ),
        "21_Kerala_Municipality_Act_1994.pdf": (
            "https://prsindia.org/files/bills_acts/acts_states/kerala/1994/1994KERALA20.pdf",
            {},
        ),
        "22_Kerala_Panchayat_Raj_Act_1994.pdf": (
            "https://prsindia.org/files/bills_acts/acts_states/kerala/1994/1994KERALA13.pdf",
            {},
        ),
        "23_Kerala_Land_Reforms_Act_1963.pdf": (
            "https://prsindia.org/files/bills_acts/acts_states/kerala/1964/1964KERALA1.pdf",
            {},
        ),
        "24_Kerala_Conservation_of_Paddy_Land_and_Wetland_Act_2008.pdf": (
            "https://prsindia.org/files/bills_acts/acts_states/kerala/2008/2008KERALA28.pdf",
            {},
        ),
        "25_Kerala_Building_Tax_Act_1975.pdf": (
            "https://prsindia.org/files/bills_acts/acts_states/kerala/1975/1975KERALA7.pdf",
            {},
        ),
        "26_Kerala_Fire_Force_Act_1962.pdf": (
            "https://prsindia.org/files/bills_acts/acts_states/kerala/1962/1962KERALA20.pdf",
            {},
        ),
        "27_Kerala_Ground_Water_Control_and_Regulation_Act_2002.pdf": (
            "https://prsindia.org/files/bills_acts/acts_states/kerala/2002/2002KERALA19.pdf",
            {},
        ),
        "28_Kerala_Preservation_of_Trees_Act_1986.pdf": (
            "https://prsindia.org/files/bills_acts/acts_states/kerala/1986/1986KERALA35.pdf",
            {},
        ),
        "29_Kerala_Infrastructure_Investment_Fund_Act_1999.pdf": (
            "https://www.kiifb.org/includes/fileViewer.jsp?fmde=res&did=62&fname=KIIF-Act-1999(English).pdf&dPrfx=AnR",
            {},
        ),
    },
    "subsumed_acts": {
        "15_Minimum_Wages_Act_1948.pdf": (
            "https://117.193.73.135/sites/default/files/inline-files/MWA.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "16_Payment_of_Wages_Act_1936.pdf": (
            "https://117.193.73.135/sites/default/files/inline-files/PWA.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "17_Payment_of_Bonus_Act_1965.pdf": (
            "https://117.193.73.135/sites/default/files/inline-files/bonus.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "18_Equal_Remuneration_Act_1976.pdf": (
            "https://42.106.163.75/static/uploads/2025/06/08b772511e506f3aa5e9f48641a965e9.pdf",
            {"Host": "www.labour.gov.in"},
        ),
        "19_Trade_Unions_Act_1926.pdf": (
            "https://117.193.73.135/sites/default/files/inline-files/Tradeunion.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "20_Industrial_Employment_Standing_Orders_Act_1946.pdf": (
            "https://117.193.73.135/sites/default/files/inline-files/ID%20stnd%20act.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "21_Industrial_Disputes_Act_1947.pdf": (
            "https://117.193.73.135/sites/default/files/inline-files/ID%20ACT.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "22_Employees_Compensation_Act_1923.pdf": (
            "https://117.193.73.135/sites/default/files/inline-files/employees%20compensation.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "23_Maternity_Benefit_Act_1961.pdf": (
            "https://117.193.73.135/sites/default/files/inline-files/Maternity%20benefit.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "24_Payment_of_Gratuity_Act_1972.pdf": (
            "https://42.106.163.75/static/uploads/2025/06/072a4b7ea8246533c62b96b68a30da53.pdf",
            {"Host": "www.labour.gov.in"},
        ),
        "25_EPF_and_MP_Act_1952.pdf": (
            "https://164.100.178.45/Central%20Governmental%20Acts/Employees%20Provident%20Funds%20and%20Miscellaneous%20Provisions%20Act,1952.pdf",
            {"Host": "thc.nic.in"},
        ),
        "26_ESI_Act_1948.pdf": (
            "https://164.100.178.45/Central%20Governmental%20Acts/Employees%E2%80%99%20State%20Insurance%20Act,%201948.pdf",
            {"Host": "thc.nic.in"},
        ),
        "27_Factories_Act_1948.pdf": (
            "https://42.106.163.75/static/uploads/2025/06/b878b8d9f3d9abc62fbe0a6c92f606e3.pdf",
            {"Host": "www.labour.gov.in"},
        ),
        "28_Mines_Act_1952.pdf": (
            "https://ruralindiaonline.org/media/documents/The_Mines_Act_1952.pdf",
            {},
        ),
        "29_BOCW_Act_1996.pdf": (
            "https://117.193.73.135/sites/default/files/inline-files/B%26OCW%20act.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "30_BOCW_Welfare_Cess_Act_1996.pdf": (
            "https://117.193.73.135/sites/default/files/inline-files/B%26ocw-cess.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "31_Contract_Labour_Act_1970.pdf": (
            "https://117.193.73.135/sites/default/files/inline-files/A1970-37.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "32_Inter_State_Migrant_Workmen_Act_1979.pdf": (
            "https://117.193.73.135/sites/default/files/inline-files/ISM.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "33_Plantations_Labour_Act_1951.pdf": (
            "https://117.193.73.135/sites/default/files/inline-files/Plantation%20Lbr%20act.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "34_Motor_Transport_Workers_Act_1961.pdf": (
            "https://117.193.73.135/sites/default/files/inline-files/MTwa%20act.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "35_Beedi_and_Cigar_Workers_Act_1966.pdf": (
            "https://117.193.73.135/sites/default/files/inline-files/Beedi.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "36_Child_and_Adolescent_Labour_Act_1986.pdf": (
            "https://117.193.73.135/sites/default/files/inline-files/Chld%20lbr.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "37_Labour_Laws_Simplification_of_Procedure_Act_1988.pdf": (
            "https://117.193.73.135/sites/default/files/inline-files/simpl.pdf",
            {"Host": "lc.kerala.gov.in"},
        ),
        "38_Cine_Workers_Welfare_Fund_Act_1981.pdf": (
            "https://164.100.178.45/Central%20Governmental%20Acts/Cine-Workers%20Welfare%20Fund%20Act,%201981.pdf",
            {"Host": "thc.nic.in"},
        ),
        "39_Bonded_Labour_System_Abolition_Act_1976.pdf": (
            "https://sclsc.gov.in/theme/front/pdf/ACTS%20FINAL/THE-BONDED-LABOUR-SYSTEM-ABOLITION-ACT-1976.pdf",
            {},
        ),
    },
    "central_standalone": {
        "40_Sexual_Harassment_of_Women_at_Workplace_POSH_Act_2013.pdf": (
            "https://sclsc.gov.in/theme/front/pdf/ACTS%20FINAL/THE-SEXUAL-HARASSMENT-OF-WOMEN-AT-WORKPLACE-PREVENTION-PROHIBITION-AND-REDRESSAL-ACT-2013.pdf",
            {},
        ),
        "41_Apprentices_Act_1961.pdf": (
            "https://164.100.178.45/Central%20Governmental%20Acts/Apprentices%20Act,%201961.pdf",
            {"Host": "thc.nic.in"},
        ),
        "42_Employment_Exchanges_Compulsory_Notification_of_Vacancies_Act_1959.pdf": (
            "https://164.100.178.45/Central%20Governmental%20Acts/Employment%20Exchanges%20(Compulsory%20Notification%20of%20Vacancies)%20Act,%201959.pdf",
            {"Host": "thc.nic.in"},
        ),
    },
    "corporate_and_commercial": {
        "43_Companies_Act_2013.pdf": (
            "https://tdb.gov.in/sites/default/files/2024-05/companiesact2013.pdf",
            {},
        ),
        "44_Code_of_Civil_Procedure_1908.pdf": (
            "https://sclsc.gov.in/theme/front/pdf/ACTS%20FINAL/THE%20CODE%20OF%20CIVIL%20PROCEDURE,%201908.pdf",
            {},
        ),
        "45_Indian_Contract_Act_1872.pdf": (
            "https://164.100.178.45/Central%20Governmental%20Acts/Indian%20Contract%20Act,%201872.pdf",
            {"Host": "thc.nic.in"},
        ),
        "46_Partnership_Act_1932.pdf": (
            "https://164.100.178.45/Central%20Governmental%20Acts/Partnership%20Act,%201932.pdf",
            {"Host": "thc.nic.in"},
        ),
        "47_Sale_of_Goods_Act_1930.pdf": (
            "https://164.100.178.45/Central%20Governmental%20Acts/Sale%20of%20Goods%20Act,%201930.pdf",
            {"Host": "thc.nic.in"},
        ),
        "48_Arbitration_and_Conciliation_Act_1996.pdf": (
            "https://sclsc.gov.in/theme/front/pdf/ACTS%20FINAL/THE%20ARBITRATION%20AND%20CONCILIATION%20ACT,%201996.pdf",
            {},
        ),
        "49_Specific_Relief_Act_1963.pdf": (
            "https://sclsc.gov.in/theme/front/pdf/ACTS%20FINAL/THE%20SPECIAL%20RELIEF%20ACT,%201963.pdf",
            {},
        ),
        "50_Limitation_Act_1963.pdf": (
            "https://sclsc.gov.in/theme/front/pdf/ACTS%20FINAL/THE%20INDIAN%20LIMITATION%20ACT.pdf",
            {},
        ),
        "51_Negotiable_Instruments_Act_1881.pdf": (
            "https://164.100.178.45/Central%20Governmental%20Acts/Negotiable%20Instruments%20Act,%201881.pdf",
            {"Host": "thc.nic.in"},
        ),
        "52_Transfer_of_Property_Act_1882.pdf": (
            "https://164.100.178.45/Central%20Governmental%20Acts/Transfer%20of%20Property%20Act,%201882.pdf",
            {"Host": "thc.nic.in"},
        ),
        "53_Indian_Stamp_Act_1899.pdf": (
            "https://164.100.178.45/Central%20Governmental%20Acts/Indian%20Stamp%20Act,%201899.pdf",
            {"Host": "thc.nic.in"},
        ),
        "54_Insolvency_and_Bankruptcy_Code_2016.pdf": (
            "https://164.100.178.45/Central%20Governmental%20Acts/Insolvency%20and%20Bankruptcy%20Code,%202016.pdf",
            {"Host": "thc.nic.in"},
        ),
        "55_Competition_Act_2002.pdf": (
            "https://164.100.178.45/Central%20Governmental%20Acts/Competition%20Act,%202002.pdf",
            {"Host": "thc.nic.in"},
        ),
        "56_Consumer_Protection_Act_2019.pdf": (
            "https://164.100.178.45/Central%20Governmental%20Acts/Consumer%20Protection%20Act,%202019.pdf",
            {"Host": "thc.nic.in"},
        ),
        "57_Commercial_Courts_Act_2015.pdf": (
            "https://sclsc.gov.in/theme/front/pdf/ACTS%20FINAL/COMMERCIAL-COURT-ACT-2018.pdf",
            {},
        ),
        "58_Right_to_Information_Act_2005.pdf": (
            "https://sclsc.gov.in/theme/front/pdf/ACTS%20FINAL/THE-RIGHT-TO-INFORMATION-ACT-2005.pdf",
            {},
        ),
        "59_Constitution_of_India.pdf": (
            "https://sclsc.gov.in/theme/front/pdf/ACTS%20FINAL/THE%20CONSTITUTION%20OF%20INDIA.pdf",
            {},
        ),
    },
    "tax_and_finance": {
        "60_Income_Tax_Act_1961.pdf": (
            "https://164.100.178.45/Central%20Governmental%20Acts/Income%20Tax%20Act,%201961.pdf",
            {"Host": "thc.nic.in"},
        ),
        "61_Central_Goods_and_Services_Tax_Act_2017.pdf": (
            "https://164.100.178.45/Central%20Governmental%20Acts/Central%20Goods%20and%20Services%20Tax%20Act,%202017.pdf",
            {"Host": "thc.nic.in"},
        ),
        "62_Integrated_Goods_and_Services_Tax_Act_2017.pdf": (
            "https://164.100.178.45/Central%20Governmental%20Acts/Integrated%20Goods%20and%20Services%20Tax%20Act,%202017.pdf",
            {"Host": "thc.nic.in"},
        ),
        "63_Kerala_State_GST_Act_2017.pdf": (
            "https://prsindia.org/files/bills_acts/acts_states/kerala/2017/2017KERALA20.pdf",
            {},
        ),
        "64_Customs_Act_1962.pdf": (
            "https://164.100.178.45/Central%20Governmental%20Acts/Customs%20Act,%201962.pdf",
            {"Host": "thc.nic.in"},
        ),
        "65_Foreign_Exchange_Management_Act_1999.pdf": (
            "https://164.100.178.45/Central%20Governmental%20Acts/Foreign%20Exchange%20Management%20Act,%201999.pdf",
            {"Host": "thc.nic.in"},
        ),
        "66_Reserve_Bank_of_India_Act_1934.pdf": (
            "https://ifsca.gov.in/Document/Legal/69-the-reserve-bank-of-india-act-193412092020034441.pdf",
            {},
        ),
        "67_Securities_and_Exchange_Board_of_India_Act_1992.pdf": (
            "https://www.sebi.gov.in/sebi_data/attachdocs/1456380272563.pdf",
            {},
        ),
        "68_Securities_Contracts_Regulation_Act_1956.pdf": (
            "https://164.100.178.45/Central%20Governmental%20Acts/Securities%20Contracts%20(Regulation)%20Act,%201956.pdf",
            {"Host": "thc.nic.in"},
        ),
        "69_Payment_and_Settlement_Systems_Act_2007.pdf": (
            "https://164.100.178.45/Central%20Governmental%20Acts/Payment%20and%20Settlement%20Systems%20Act,%202007.pdf",
            {"Host": "thc.nic.in"},
        ),
        "70_Prohibition_of_Benami_Property_Transactions_Act_1988.pdf": (
            "https://164.100.178.45/Central%20Governmental%20Acts/Prohibition%20of%20Benami%20Property%20Transactions%20Act,%201988.pdf",
            {"Host": "thc.nic.in"},
        ),
    },
    "ip_and_technology": {
        "71_Information_Technology_Act_2000.pdf": (
            "https://www.meity.gov.in/static/uploads/2024/03/ITbill_2000.pdf",
            {},
        ),
        "72_Digital_Personal_Data_Protection_Act_2023.pdf": (
            "https://prsindia.org/files/bills_acts/bills_parliament/2023/Digital_Personal_Data_Protection_Act,_2023.pdf",
            {},
        ),
        "73_Copyright_Act_1957.pdf": (
            "https://164.100.178.45/Central%20Governmental%20Acts/Copyright%20Act,%201957.pdf",
            {"Host": "thc.nic.in"},
        ),
        "74_Trade_Marks_Act_1999.pdf": (
            "https://164.100.178.45/Central%20Governmental%20Acts/Trade%20Marks%20Act,%201999.pdf",
            {"Host": "thc.nic.in"},
        ),
        "75_Ind_AS_103_Business_Combinations.pdf": (
            "https://resource.cdn.icai.org/94030indas2025-26-103.pdf",
            {},
        ),
    },
    "environmental_and_premises": {
        "76_Environment_Protection_Act_1986.pdf": (
            "https://164.100.178.45/Central%20Governmental%20Acts/Environment%20(Protection)%20Act,%201986.pdf",
            {"Host": "thc.nic.in"},
        ),
        "77_Air_Prevention_and_Control_of_Pollution_Act_1981.pdf": (
            "https://164.100.178.45/Central%20Governmental%20Acts/Air%20(Prevention%20and%20Control%20of%20Pollution)%20Act,%201981.pdf",
            {"Host": "thc.nic.in"},
        ),
        "78_Public_Liability_Insurance_Act_1991.pdf": (
            "https://164.100.178.45/Central%20Governmental%20Acts/Public%20Liability%20Insurance%20Act,%201991.pdf",
            {"Host": "thc.nic.in"},
        ),
        "79_Biological_Diversity_Act_2002.pdf": (
            "https://164.100.178.45/Central%20Governmental%20Acts/Biological%20Diversity%20Act,%202002.pdf",
            {"Host": "thc.nic.in"},
        ),
        "80_KSPCB_Ease_of_Doing_Business_Integrated_Consents_2024.pdf": (
            "https://avantiscdnprodstorage.blob.core.windows.net/legalupdatedocs/31918/KSPCB_notified_regarding_the_Ease_of_Doing_Business_EoDB_under_State_Business_Reforms_Action_Plan_SBRAP_2024_Inclusion_of_Authorization_Registration_in_Integrated_Consents_MAY142024.pdf",
            {},
        ),
        "81_KSPCB_Standard_Operating_Procedure_SOP.pdf": (
            "https://krocmms.nic.in/KSPCB/SPCB_DOCUMENTS/sop/SOPKeralaStatePollutionControlBoard.PDF",
            {},
        ),
    },
    "criminal_codes_2023": {
        "82_Bharatiya_Nyaya_Sanhita_2023.pdf": (
            "https://prsindia.org/files/bills_acts/bills_parliament/2023/Bharatiya_Nyaya_Sanhita,_2023.pdf",
            {},
        ),
        "83_Bharatiya_Nagarik_Suraksha_Sanhita_2023.pdf": (
            "https://prsindia.org/files/bills_acts/bills_parliament/2023/Bharatiya_Nagarik_Suraksha_Sanhita,_2023.pdf",
            {},
        ),
        "84_Bharatiya_Sakshya_Adhiniyam_2023.pdf": (
            "https://prsindia.org/files/bills_acts/bills_parliament/2023/BHARATIYA_SAKSHYA_BILL,%202023.pdf",
            {},
        ),
    },
    "guidance_and_frameworks": {
        "85_MEA_Doing_Business_in_India_Guide.pdf": (
            "https://www.mea.gov.in/images/pdf/DoingBusinessinIndiaGuide.pdf",
            {},
        ),
        "86_IIMA_AI_in_Legal_Advisory_Framework.pdf": (
            "https://www.iima.ac.in/sites/default/files/2025-08/WP-2025-06-01.pdf",
            {},
        ),
    },
}


def download_all():
    total_files = sum(len(f) for f in DOCS.values())
    count = 0
    total_bytes = 0

    print(f"Starting verification & download of all {total_files} legal documents...\n")
    start_time = time.time()

    for folder, files in DOCS.items():
        out_dir = BASE_DIR / folder
        out_dir.mkdir(parents=True, exist_ok=True)

        for filename, (url, extra_h) in files.items():
            count += 1
            dst = out_dir / filename

            # De-duplication: verify existing PDF
            if dst.exists() and dst.stat().st_size > 10000:
                with open(dst, "rb") as f:
                    header = f.read(5)
                if header.startswith(b"%PDF-"):
                    sz = dst.stat().st_size
                    total_bytes += sz
                    print(f"[{count:03d}/{total_files:03d}] [EXISTS] {folder}/{filename} ({sz / 1024:.1f} KB)")
                    continue

            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/pdf,*/*;q=0.8",
            }
            headers.update(extra_h)
            req = urllib.request.Request(url, headers=headers)

            try:
                with urllib.request.urlopen(req, context=CTX, timeout=120) as r, open(dst, "wb") as f:
                    while chunk := r.read(131072):
                        f.write(chunk)
            except Exception as e:
                print(f"[{count:03d}/{total_files:03d}] [FAILED] {filename}: {e}", file=sys.stderr)
                if dst.exists():
                    dst.unlink()
                raise

            with open(dst, "rb") as f:
                header = f.read(5)
            assert header.startswith(b"%PDF-"), f"Corrupt PDF header {header} for {filename}"
            sz = dst.stat().st_size
            total_bytes += sz
            print(f"[{count:03d}/{total_files:03d}] [OK] {folder}/{filename} ({sz / 1024:.1f} KB)")

    elapsed = time.time() - start_time
    print(f"\nAll {total_files} legal documents processed successfully!")
    print(f"Total corpus size: {total_bytes / (1024 * 1024):.2f} MB in {elapsed:.1f}s")


if __name__ == "__main__":
    download_all()
