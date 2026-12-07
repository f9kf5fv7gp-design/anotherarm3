"""Public aggregate demo snapshot, observed on 2026-12-07. Not crime statistics."""
CATEGORIES=['Sexual assault','Attempted sexual assault','Sexual coercion','Unwanted sexual contact','Sexual harassment','Other sexual violence']
VERIFICATION=['Unverified report','Corroborated report','Officially reported','Court-established']
# id, name, public circle center, observed count, category counts, status counts
ROWS=[
(12,'Hebbal North',13.0358,77.597,5,[3,0,1,1,0,0],[4,1,0,0]),
(15,'Yelahanka Edge',13.1007,77.5963,12,[1,1,1,4,3,2],[7,3,1,1]),
(18,'Jakkur',13.0785,77.607,22,[4,6,0,3,5,4],[14,3,3,2]),
(21,'Thanisandra',13.056,77.634,18,[5,2,3,4,2,2],[15,1,1,1]),
(24,'Hennur',13.037,77.64,14,[2,1,4,2,5,0],[8,3,1,2]),
(27,'Banaswadi',13.0104,77.648,8,[1,0,2,1,3,1],[8,0,0,0]),
(30,'Malleshwaram',13.0035,77.57,13,[1,1,5,1,2,3],[7,4,2,0]),
(33,'Sadashivanagar',13.0068,77.58,25,[3,2,5,2,12,1],[20,2,3,0]),
(36,'RT Nagar',13.0212,77.5946,22,[3,3,3,4,8,1],[15,3,3,1]),
(39,'Frazer Town',12.998,77.615,23,[2,4,4,9,4,0],[14,5,4,0]),
(42,'Indiranagar',12.9784,77.6408,32,[5,5,4,10,5,3],[24,4,4,0]),
(45,'KR Puram',13.007,77.695,14,[2,2,1,1,6,2],[9,3,2,0]),
(48,'Rajajinagar',12.991,77.555,29,[6,3,6,9,2,3],[22,4,3,0]),
(51,'Majestic',12.9767,77.5713,37,[5,2,2,17,10,1],[23,9,5,0]),
(54,'MG Road',12.9756,77.6066,30,[5,4,2,5,9,5],[15,10,5,0]),
(57,'Ulsoor',12.981,77.62,44,[7,7,4,13,9,4],[28,6,8,2]),
(60,'Domlur',12.961,77.6387,36,[5,2,2,11,11,5],[23,9,4,0]),
(63,'Whitefield West',12.9698,77.75,34,[8,7,2,8,8,1],[21,10,3,0]),
(66,'Vijayanagar',12.9719,77.53,23,[2,1,0,6,10,4],[14,6,3,0]),
(69,'Chamarajpet',12.96,77.565,40,[11,7,3,8,7,4],[29,5,4,2]),
(72,'Lalbagh',12.9507,77.5848,49,[8,4,2,14,15,6],[35,9,4,1]),
(75,'Koramangala',12.9352,77.6245,21,[5,1,5,5,5,0],[17,2,1,1]),
(78,'HSR Layout',12.9116,77.6474,13,[2,2,1,3,4,1],[9,4,0,0]),
(81,'Bellandur',12.926,77.6762,9,[2,2,0,4,1,0],[4,4,1,0]),
(84,'Kengeri Edge',12.908,77.485,6,[0,0,1,3,2,0],[2,4,0,0]),
(87,'Banashankari',12.9255,77.5468,14,[5,1,1,3,4,0],[10,2,1,1]),
(90,'Jayanagar',12.925,77.5938,18,[6,2,2,1,4,3],[11,4,3,0]),
(93,'BTM Layout',12.9166,77.6101,19,[3,0,4,4,5,3],[15,3,0,1]),
(96,'Electronic City North',12.8452,77.6602,17,[3,0,2,5,4,3],[8,4,4,1]),
(99,'Sarjapur Road',12.901,77.69,11,[3,3,2,0,3,0],[5,5,1,0]),
]
CIRCLES=[dict(id=f'BLR-{i:03}',name=n,lat=lat,lon=lon,count=count,categories=dict(zip(CATEGORIES,cat)),verification=dict(zip(VERIFICATION,st))) for i,n,lat,lon,count,cat,st in ROWS]
BY_ID={c['id']:c for c in CIRCLES}
NOTICES=[
(18,21,'Review',None),(33,25,'Request sent','Transit Authority'),(36,22,'Awaiting response','Municipal Safety Cell'),(39,23,'Response received','University Committee'),(42,32,'Follow-up','Ward Office'),(48,29,'Monitoring','Transit Authority'),(51,37,'Review',None),(54,30,'Request sent','University Committee'),(57,44,'Awaiting response','Ward Office'),(60,36,'Response received','Transit Authority'),(63,33,'Follow-up','Municipal Safety Cell'),(66,23,'Monitoring','University Committee'),(69,40,'Review',None),(72,48,'Request sent','Transit Authority'),(75,21,'Awaiting response','Municipal Safety Cell')]
NOTICE_DATA=[dict(id=f'BLR-{i:03}',count=n,status=s,authority=('Fictional '+a if a else None)) for i,n,s,a in NOTICES]
SNAPSHOT=dict(source='Original Another ARM fictional demonstration / map',observed='2026-12-07',period='Jan–Oct 2026',total=sum(c['count'] for c in CIRCLES),base_total=651,site_test_count=7,circles=CIRCLES,notices=NOTICE_DATA,response_rate=40)
assert all(sum(c['categories'].values())==sum(c['verification'].values())==c['count'] for c in CIRCLES)
assert SNAPSHOT['total']==658
# Derived from plotted monthly points and the labelled chart scale on /explore.
SNAPSHOT['monthly']=dict(zip(['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct'],[72,59,67,60,71,69,58,55,75,72]))
assert sum(SNAPSHOT['monthly'].values())==SNAPSHOT['total']
