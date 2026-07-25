"""Seed Bangladesh administrative address data (Division → District → Upazila → Union)."""

from app import create_app, db
from app.models import Division, District, Upazila, Union, Village


def seed_address_geo():
    app = create_app()
    with app.app_context():
        if Division.query.first():
            print("Address geo data already exists. Skipping.")
            return

        # Division data: {division: {district: [upazilas]}}
        data = {
            "Barishal": {
                "Barguna": ["Amtali", "Bamna", "Betagi", "Barguna Sadar", "Patharghata", "Taltali"],
                "Barishal": ["Barishal Sadar", "Babuganj", "Bakerganj", "Banaripara", "Gaurnadi", "Hizla", "Mehendiganj", "Muladi", "Wazirpur"],
                "Bhola": ["Bhola Sadar", "Burhanuddin", "Char Fasson", "Daulatkhan", "Lalmohan", "Manpura", "Tazumuddin"],
                "Jhalokathi": ["Jhalokathi Sadar", "Kathalia", "Nalchity", "Rajapur"],
                "Patuakhali": ["Patuakhali Sadar", "Bauphal", "Dashmina", "Galachipa", "Kalapara", "Mirzaganj", "Rangabali", "Dumki"],
                "Pirojpur": ["Pirojpur Sadar", "Bhandaria", "Kawkhali", "Mathbaria", "Nazirpur", "Nesarabad", "Sthankhira"],
            },
            "Chattogram": {
                "Bandarban": ["Alikadam", "Bandarban Sadar", "Lama", "Naikhongchhari", "Rowangchhari", "Ruma", "Thanchi"],
                "Brahmanbaria": ["Ashuganj", "Brahmanbaria Sadar", "Bancharampur", "Bijoynagar", "Kasba", "Nabinagar", "Nasirnagar", "Sarail"],
                "Chandpur": ["Chandpur Sadar", "Faridganj", "Haimchar", "Haziganj", "Kachua", "Matlab Dakshin", "Matlab Uttar", "Shahrasti"],
                "Chattogram": ["Anwara", "Banshkhali", "Boalkhali", "Chandanaish", "Chattogram Sadar", "Fatikchhari", "Hathazari", "Lohagara", "Mirsharai", "Patiya", "Rangunia", "Raozan", "Sandwip", "Satkania", "Sitakunda"],
                "Cox's Bazar": ["Cox's Bazar Sadar", "Chakaria", "Kutubdia", "Maheshkhali", "Ramu", "Teknaf", "Ukhia"],
                "Cumilla": ["Barura", "Brahmanpara", "Burichang", "Chandina", "Chauddagram", "Cumilla Sadar", "Cumilla Cantonment", "Debidwar", "Homna", "Laksam", "Langadkhila", "Meghna", "Muradnagar", "Nangalkot", "Titas"],
                "Feni": ["Chhagalnaiya", "Daganbhuiyan", "Feni Sadar", "Fulgazi", "Parshuram"],
                "Khagrachhari": ["Dighinala", "Khagrachhari Sadar", "Lakshmichhari", "Mahalchhari", "Manikchhari", "Matiranga", "Panchhari", "Ramgarh"],
                "Lakshmipur": ["Campany Bazar", "Lakshmipur Sadar", "Raipur", "Ramgati", "Ramganj"],
                "Noakhali": ["Begumganj", "Chatkhil", "Companiganj", "Hatiya", "Kabirhat", "Noakhali Sadar", "Senbagh", "Sonaimuri", "Subarnachar"],
                "Rangamati": ["Bagaichhari", "Barkal", "Jurachhari", "Kaptai", "Langadkhila", "Naniarchar", "Rajasthali", "Rangamati Sadar"],
            },
            "Dhaka": {
                "Faridpur": ["Alfadanga", "Bhanga", "Boalmari", "Charbhadrasan", "Faridpur Sadar", "Madukhli", "Nagarkanda", "Sadarpur", "Saltha"],
                "Gazipur": ["Gazipur Sadar", "Kaliakair", "Kaliganj", "Kapasia", "Sreepur"],
                "Gopalganj": ["Gopalganj Sadar", "Kashiani", "Kotalipara", "Mukhedpur", "Tungipara"],
                "Kishoreganj": ["Austagram", "Bajitpur", "Bhairab", "Hossainpur", "Itna", "Karimganj", "Katiadi", "Kishoreganj Sadar", "Kuliarchar", "Mithamain", "Nikli", "Pakundia", "Tarail"],
                "Madaripur": ["Dasar", "Kalkini", "Madaripur Sadar", "Rajoir", "Shibchar"],
                "Manikganj": ["Daultpur", "Ghior", "Harirampur", "Manikganj Sadar", "Saturia", "Singair", "Shivalaya"],
                "Munshiganj": ["Gazaria", "Lohajang", "Munshiganj Sadar", "Sirajdikhan", "Sreenagar", "Tongibari"],
                "Narayanganj": ["Araihazar", "Bandar", "Fatullah", "Narayanganj Sadar", "Rupganj", "Sonargaon"],
                "Narsingdi": ["Belabo", "Monohardi", "Narsingdi Sadar", "Palash", "Raipura", "Shibpur"],
                "Rajbari": ["Baliakandi", "Kalukhali", "Pangsha", "Rajbari Sadar"],
                "Shariatpur": ["Bhedarganj", "Damudya", "Gosairhat", "Naria", "Shariatpur Sadar", "Zajira"],
            },
            "Khulna": {
                "Bagerhat": ["Bagerhat Sadar", "Chitalmari", "Fakirhat", "Kachua", "Mollahat", "Mongla", "Rampal", "Sharankhola"],
                "Chuadanga": ["Alamdanga", "Chuadanga Sadar", "Damurhuda", "Jibannagar"],
                "Jashore": ["Abhaynagar", "Bagherpara", "Chaugachha", "Jhikargachha", "Jashore Sadar", "Keshabpur", "Monirampur", "Sharsha"],
                "Jhenaidah": ["Harinakunda", "Jhenaidah Sadar", "Kaliganj", "Kotchandpur", "Maheshpur", "Shakhipur"],
                "Khulna": ["Batiaghata", "Dacope", "Dumuria", "Dighalia", "Khalishpur", "Khulna Sadar", "Koyra", "Paikgachha", "Phultala", "Rupsa", "Terokhada"],
                "Kushtia": ["Bheramara", "Daulatpur", "Khoksa", "Kumarkhali", "Kushtia Sadar", "Mirpur", "Tangail"],
                "Magura": ["Magura Sadar", "Mohammadpur", "Shalikha", "Sreepur"],
                "Meherpur": ["Gangni", "Meherpur Sadar", "Mujibnagar"],
                "Narail": ["Kalia", "Lohagara", "Narail Sadar", "Rupganj"],
                "Satkhira": ["Assasuni", "Debhata", "Kalaroa", "Kaliganj", "Patkelghata", "Satkhira Sadar", "Shyamnagar", "Tala"],
            },
            "Mymensingh": {
                "Jamalpur": ["Bakshiganj", "Dewanganj", "Islampur", "Jamalpur Sadar", "Madarganj", "Melandaha", "Sarishabari"],
                "Mymensingh": ["Bhaluka", "Dhobaura", "Fulbaria", "Gaffargaon", "Gauripur", "Ishwarganj", "Mymensingh Sadar", "Muktagachha", "Phulpur", "Trishal"],
                "Netrakona": ["Atpara", "Barhatta", "Durgapur", "Khaliajuri", "Kalmakanda", "Kendua", "Madan", "Mohanganj", "Netrakona Sadar", "Purbadhala"],
                "Sherpur": ["Jhenaigati", "Nakla", "Nalitabari", "Sherpur Sadar", "Sreebardi"],
            },
            "Rajshahi": {
                "Bogura": ["Adamdighi", "Bogura Sadar", "Dhunat", "Dhupchanchia", "Gabtali", "Kahaloo", "Nandigram", "Sariakandi", "Shajahanpur", "Shibganj", "Sonatala"],
                "Chapainawabganj": ["Bholahat", "Chapainawabganj Sadar", "Gomastapur", "Nachole", "Niamatpur", "Rohanpur", "Santhia"],
                "Joypurhat": ["Akkelpur", "Joypurhat Sadar", "Kalai", "Khetlal", "Panchbibi"],
                "Naogaon": ["Atrai", "Badalgachi", "Dhamoirhat", "Manda", "Mahadevpur", "Naogaon Sadar", "Niamatpur", "Nizampur", "Porsha", "Raninagar", "Sapahar"],
                "Natore": ["Bagatipara", "Baraigram", "Gurudaspur", "Lalpur", "Natore Sadar", "Singra"],
                "Chapai Nawabganj": ["Bholahat", "Chapainawabganj Sadar", "Gomastapur", "Nachole", "Niamatpur"],
                "Pabna": ["Ataikula", "Atgharia", "Bera", "Bhangura", "Chatmohar", "Ishwardi", "Pabna Sadar", "Santhia", "Sujanagar"],
                "Rajshahi": ["Bagha", "Bagmara", "Charghat", "Durgapur", "Godagari", "Mohanpur", "Paba", "Puthia", "Rajshahi Sadar", "Tanore"],
                "Sirajganj": ["Belkuchi", "Kamarkhanda", "Kazipur", "Raiganj", "Shahjadpur", "Sirajganj Sadar", "Tarash", "Ullahpara"],
            },
            "Rangpur": {
                "Dinajpur": ["Birampur", "Birganj", "Biral", "Dinajpur Sadar", "Ghoraghat", "Hakimpur", "Kaharole", "Khanbil", "Nawabganj", "Parbatipur"],
                "Gaibandha": ["Bonarpara", "Gaibandha Sadar", "Gobindaganj", "Palashbari", "Sadullapur", "Saghata", "Sundarganj"],
                "Kurigram": ["Bhurungamari", "Char Rajibpur", "Chilmari", "Kurigram Sadar", "Nageshwari", "Phulbari", "Rajarhat", "Raomari", "Ulipur"],
                "Lalmonirhat": ["Aditmari", "Hatibandha", "Kaliganj", "Lalmonirhat Sadar", "Patigram"],
                "Nilphamari": ["Dimla", "Domar", "Jaldhaka", "Kishoreganj", "Nilphamari Sadar", "Panchagarh", "Saidpur"],
                "Panchagarh": ["Atwari", "Boda", "Debiganj", "Panchagarh Sadar", "Tetulia"],
                "Rangpur": ["Badarganj", "Gangachara", "Kaunia", "Mithapukur", "Pirgachha", "Pirganj", "Rangpur Sadar", "Taraganj"],
                "Thakurgaon": ["Baliadangi", "Haripur", "Pirganj", "Ranisankail", "Thakurgaon Sadar"],
            },
            "Sylhet": {
                "Habiganj": ["Ajmiriganj", "Baniachong", "Bahubal", "Chunarughat", "Habiganj Sadar", "Lakhai", "Madhabpur", "Nabiganj", "Shayestaganj"],
                "Moulvibazar": ["Barlekha", "Juri", "Kamalganj", "Kulaura", "Moulvibazar Sadar", "Rajnagar", "Sreemangal"],
                "Sunamganj": ["Bishwamvarpur", "Chhatak", "Derai", "Dharmanagar", "Dakshin Sunamganj", "Jagannathpur", "Jamalganj", "Shullah", "Sunamganj Sadar", "Tahirpur"],
                "Sylhet": ["Balaganj", "Bishwanath", "Companiganj", "Dakshin Surma", "Fenchuganj", "Golapganj", "Gowainghat", "Jaintiapur", "Kanaighat", "Osmani", "Sylhet Sadar", "Zakiganj"],
            },
        }

        total_div = 0
        total_dist = 0
        total_upa = 0

        for div_name, districts in data.items():
            division = Division(name=div_name)
            db.session.add(division)
            db.session.flush()
            total_div += 1

            for dist_name, upazilas in districts.items():
                district = District(name=dist_name, division_id=division.id)
                db.session.add(district)
                db.session.flush()
                total_dist += 1

                for upa_name in upazilas:
                    upazila = Upazila(name=upa_name, district_id=district.id)
                    db.session.add(upazila)
                    db.session.flush()
                    total_upa += 1

        db.session.commit()
        print("Address geo data seeded successfully.")
        print(f"  Divisions: {total_div}")
        print(f"  Districts: {total_dist}")
        print(f"  Upazilas: {total_upa}")


if __name__ == "__main__":
    seed_address_geo()
