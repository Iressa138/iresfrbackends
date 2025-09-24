import requests
import random
import secrets
import time
import threading
from flask import Flask, jsonify, request
from datetime import datetime, timezone

class GameInfo:
    def __init__(self):
        self.TitleId = "1D8CA4"
        self.SecretKey = "EN4U5Q5MPJPD1PX79ONM486X9GRN1QDNDYFQZ37T3J3P6JZOX8"
        self.ApiKey = "OC|7827748027319830|9e03194a2f0b31991c313b053b326077"

    def GetAuthHeaders(self) -> dict:
        return {
            "content-type": "application/json",
            "X-SecretKey": self.SecretKey
        }

    def GetTitle(self) -> str:
        return self.TitleId

settings = GameInfo()

settings.TitleId = "1D8CA4"
settings.SecretKey = "EN4U5Q5MPJPD1PX79ONM486X9GRN1QDNDYFQZ37T3J3P6JZOX8"
settings.ApiKey = "OC|7827748027319830|9e03194a2f0b31991c313b053b326077"

playfabCache = {}
muteCache = {}

nonce_store = {}
used_nonce_store = {}
_nonce_lock = threading.Lock()

NONCE_DEFAULT_TTL = 60

USED_NONCE_RETENTION = 300 

def _cleanup_expired():
    """Clean expired nonces (best-effort)."""
    now = int(time.time())
    with _nonce_lock:
        for d in (nonce_store, used_nonce_store):
            expired = [k for k, v in d.items() if v[ -1 ] <= now]
            for k in expired:
                d.pop(k, None)

def create_server_nonce(user_id: str | None, ttl: int = NONCE_DEFAULT_TTL) -> dict:
    n = secrets.token_urlsafe(32)
    expiry = int(time.time()) + ttl
    with _nonce_lock:
        nonce_store[n] = (user_id, expiry)
    return {"nonce": n, "expires_at": expiry}

def mark_nonce_used(nonce: str, ttl: int = USED_NONCE_RETENTION):
    expiry = int(time.time()) + ttl
    with _nonce_lock:
        used_nonce_store[nonce] = (True, expiry)

def is_nonce_used(nonce: str) -> bool:
    with _nonce_lock:
        return nonce in used_nonce_store

def validate_server_nonce(nonce: str, user_id: str | None) -> bool:
    now = int(time.time())
    with _nonce_lock:
        entry = nonce_store.get(nonce)
        if not entry:
            return False
        stored_user_id, expiry = entry
        if expiry <= now:
            nonce_store.pop(nonce, None)
            return False
        if stored_user_id is not None and user_id is not None:
            if not secrets.compare_digest(str(stored_user_id), str(user_id)):
                return False
        nonce_store.pop(nonce, None)
        used_nonce_store[nonce] = (True, now + USED_NONCE_RETENTION)
        return True
def GetIsOculusNonceValid(nonce: str, oculusId: str) -> bool:
    if not nonce or not oculusId:
        return False

    if is_nonce_used(nonce):
        return False

    try:
        url = f"https://graph.oculus.com/user_nonce_validate"
        params = {"nonce": nonce, "user_id": oculusId, "access_token": settings.ApiKey}
        resp = requests.get(url, params=params, timeout=6)
        if resp.status_code != 200:
            return False
        body = resp.json()
        if bool(body.get("is_valid")):
            mark_nonce_used(nonce)
            return True
        return False
    except Exception:
        return False

def get_json_safe():
    if not request.is_json:
        return None
    try:
        return request.get_json()
    except Exception:
        return None
def ReturnFunctionJson(data, funcname, funcparam={}):
    rjson = data.get("FunctionParameter", {})
    userId = rjson.get("CallerEntityProfile", {}).get("Lineage", {}).get("TitlePlayerAccountId")
    req = requests.post(
        url=f"https://{settings.TitleId}.playfabapi.com/Server/ExecuteCloudScript",
        json={
            "PlayFabId": userId,
            "FunctionName": funcname,
            "FunctionParameter": funcparam
        },
        headers=settings.GetAuthHeaders()
    )

    if req.status_code == 200:
        return jsonify(req.json().get("data").get("FunctionResult")), req.status_code
    else:
        return jsonify({}), req.status_code

app = Flask(__name__)

@app.route("/", methods=["POST", "GET"])
def main():
    return "it workie"

@app.route("/api/GetServerNonce", methods=["POST"])
def get_server_nonce_route():
    data = get_json_safe()
    user_id = None
    if data:
        user_id = data.get("userId")
    result = create_server_nonce(user_id)
    return jsonify(result), 200

@app.route("/api/PlayFabAuthentication", methods=["POST", "GET"])
def playfabauthentication():
    rjson = get_json_safe()
    if rjson is None:
        return jsonify({"Message": "Invalid or missing JSON body", "Error": "BadRequest-InvalidJSON"}), 400

    required = ["CustomId", "Nonce", "AppId", "Platform", "OculusId"]
    for p in required:
        if rjson.get(p) is None:
            return jsonify({"Message": f"Missing {p} parameter", "Error": f"BadRequest-No{p}"}), 400

    if rjson.get("AppId") != settings.TitleId:
        return jsonify({"Message": "Request sent for the wrong App ID", "Error": "BadRequest-AppIdMismatch"}), 400

    if not (rjson.get("CustomId").startswith("OC") or rjson.get("CustomId").startswith("PI")):
        return jsonify({"Message": "Bad request", "Error": "BadRequest-No OC or PI Prefix"}), 400

    if rjson.get("Platform") == "Windows":
        return jsonify({"Message": "scary hacker", "Error": "Forbidden-Platform"}), 40

    nonce = rjson.get("Nonce")
    oculus_id = rjson.get("OculusId")
    if not GetIsOculusNonceValid(nonce, oculus_id):
        return jsonify({"Message": "Invalid or replayed nonce", "Error": "BadRequest-InvalidNonce"}), 403
    custom_id = rjson.get("CustomId")
    if custom_id == "OCULUS0":
        ban_req = requests.post(
            url=f"https://{settings.TitleId}.playfabapi.com/Admin/BanUsers",
            json={
                "Bans": [
                    {
                        "PlayFabId": rjson.get("currentPlayerId"),
                        "DurationInHours": None,
                        "Reason": "CHEATING."
                    }
                ]
            },
            headers=settings.GetAuthHeaders()
        )
        if ban_req.status_code == 200:
            return jsonify({"Message": "bro was banned for: Lemonloader", "Error": "Banned"}), 403
        else:
            return jsonify({"Message": "Failed to ban user", "Error": "InternalError"}), 500

    url = f"https://{settings.TitleId}.playfabapi.com/Server/LoginWithServerCustomId"
    login_request = requests.post(
        url=url,
        json={
            "ServerCustomId": custom_id,
            "CreateAccount": True
        },
        headers=settings.GetAuthHeaders()
    )

    if login_request.status_code == 200:
        data = login_request.json().get("data")
        sessionTicket = data.get("SessionTicket")
        entityToken = data.get("EntityToken").get("EntityToken")
        playFabId = data.get("PlayFabId")
        entityType = data.get("EntityToken").get("Entity").get("Type")
        entityId = data.get("EntityToken").get("Entity").get("Id")
        try:
            print(requests.post(
                url=f"https://{settings.TitleId}.playfabapi.com/Client/LinkCustomID",
                json={
                    "ForceLink": True,
                    "CustomId": custom_id
                },
                headers=settings.GetAuthHeaders()
            ).json())
        except Exception:
            pass

        return jsonify({
            "PlayFabId": playFabId,
            "SessionTicket": sessionTicket,
            "EntityToken": entityToken,
            "EntityId": entityId,
            "EntityType": entityType
        })
    else:
        status = login_request.status_code
        try:
            body = login_request.json()
        except Exception:
            body = {}
        if status == 403:
            if body.get('errorCode') == 1002:
                ban_details = body.get('errorDetails', {})
                ban_expiration_key = next(iter(ban_details.keys()), None)
                ban_expiration_list = ban_details.get(ban_expiration_key, [])
                ban_expiration = ban_expiration_list[0] if len(ban_expiration_list) > 0 else "No expiration date provided."
                return jsonify({
                    'BanMessage': ban_expiration_key,
                    'BanExpirationTime': ban_expiration
                }), 403
            else:
                return jsonify({
                    'Error': 'PlayFab Error',
                    'Message': body.get('errorMessage', 'Forbidden without ban information.')
                }), 403
        else:
            return jsonify({
                'Error': 'PlayFab Error',
                'Message': body.get('errorMessage', 'An error occurred.')
            }), status
        
@app.route("/api/ConsumeOculusIAP", methods=["POST", "GET"])
def consumeoculusiap():
    rjson = get_json_safe()
    if rjson is None:
        return jsonify({"Message": "Invalid or missing JSON body", "Error": "BadRequest-InvalidJSON"}), 400

    accessToken = rjson.get("userToken")
    userId = rjson.get("userID")
    nonce = rjson.get("nonce")
    sku = rjson.get("sku")

    if not userId or not nonce:
        return jsonify({"Message": "Missing userID or nonce", "Error": "BadRequest-MissingFields"}), 400
    if not GetIsOculusNonceValid(nonce, userId):
        return jsonify({"Message": "Invalid or replayed nonce", "Error": "BadRequest-InvalidNonce"}), 403

    try:
        req = requests.post(
            url=f"https://graph.oculus.com/consume_entitlement",
            params={"nonce": nonce, "user_id": userId, "sku": sku, "access_token": settings.ApiKey},
            timeout=6
        )
        if req.status_code == 200 and bool(req.json().get("success")):
            return jsonify({"result": True})
        else:
            return jsonify({"error": True}), 400
    except Exception:
        return jsonify({"error": True}), 500
@app.route("/api/photon", methods=["POST", "GET"])
def photonauth():
    rjson = get_json_safe()
    if rjson is None:
        return jsonify({"Error": "Bad request", "Message": "Invalid or missing JSON body"}), 400

    Ticket = rjson.get("Ticket") or rjson.get("ticket")
    Nonce = rjson.get("Nonce") or rjson.get("nonce")
    Platform = rjson.get("Platform") or rjson.get("platform")
    UserId = rjson.get("UserId") or rjson.get("userId")
    nickName = rjson.get("username") or rjson.get("nickName")
    if request.method.upper() not in ("GET", "POST"):
        return jsonify({"Message": "use post or get method instead of " + request.method.upper()}), 405
    if not Ticket:
        return jsonify({'resultCode': 2, 'message': 'Missing ticket', 'userId': None, 'nickname': None}), 400

    userId_from_ticket = None
    try:
        userId_from_ticket = Ticket.split('-')[0] if Ticket else None
    except Exception:
        userId_from_ticket = None

    if userId_from_ticket is None or len(userId_from_ticket) != 16:
        return jsonify({'resultCode': 2, 'message': 'FUH', 'userId': None, 'nickname': None})
    if Platform != 'Quest':
        return jsonify({'Error': 'Bad request', 'Message': 'Invalid platform!'}), 403
    if not Nonce:
        return jsonify({'Error': 'Bad request', 'Message': 'You are not authenticated!'}), 403
    if not GetIsOculusNonceValid(Nonce, UserId or userId_from_ticket):
        return jsonify({'resultCode': 0, 'message': 'Invalid or replayed nonce', 'userId': None, 'nickname': None}), 403
    try:
        req = requests.post(
            url=f"https://{settings.TitleId}.playfabapi.com/Server/GetUserAccountInfo",
            json={"PlayFabId": userId_from_ticket},
            headers=settings.GetAuthHeaders(),
            timeout=6
        )
    except Exception:
        return jsonify({'resultCode': 0, 'message': "PlayFab request failed", 'userId': None, 'nickname': None}), 500

    if req.status_code == 200:
        body = req.json()
        nickname = body.get("UserInfo", {}).get("UserAccountInfo", {}).get("Username")
        if not nickname:
            nickname = None
        return jsonify({
            'resultCode': 1,
            'message': f'Authenticated {userId_from_ticket.lower()} title {settings.TitleId.lower()}',
            'userId': f'{userId_from_ticket.upper()}',
            'nickname': nickname
        })
    else:
        return jsonify({'resultCode': 0, 'message': "Something is wrong", 'userId': None, 'nickname': None}), 500

@app.route("/api/CachePlayFabId", methods=["POST", "GET"])
def cacheplatfabid():
    rjson = get_json_safe()
    if rjson is None:
        return jsonify({"Message": "Invalid or missing JSON body", "Error": "BadRequest-InvalidJSON"}), 400
    playfabCache[rjson.get("PlayFabId")] = rjson
    return jsonify({"Message": "Success"}), 200

@app.route('/api/TitleData', methods=['POST'])
def titled_data():
    return jsonify({"MOTD": "pp"})

@app.route("/api/CheckForBadName", methods=["POST", "GET"])
def checkforbadname():
    rjson = get_json_safe()
    if rjson is None:
        return jsonify({"Message": "Invalid or missing JSON body", "Error": "BadRequest-InvalidJSON"}), 400
    function_result = rjson.get("FunctionArgument", {})
    playfab_id = rjson.get("CallerEntityProfile", {}).get("Lineage", {}).get("MasterPlayerAccountId")
    name = function_result.get("name", "").upper()
    forRoom = function_result.get("forRoom", False)

    if forRoom:
        return jsonify({"result": 0})

    link_response = requests.post(
        url=f"https://{settings.TitleId}.playfabapi.com/Admin/UpdateUserTitleDisplayName",
        json={
            "DisplayName": name,
            "PlayFabId": playfab_id,
        },
        headers=settings.GetAuthHeaders(),
    ).json()
    return jsonify({"result": 0})

@app.route("/api/GetAcceptedAgreements", methods=['POST', 'GET'])
def GetAcceptedAgreements():
    return jsonify({"PrivacyPolicy": "1.1.67", "TOS": "11.05.22.2"}), 200

@app.route("/api/SubmitAcceptedAgreements", methods=['POST', 'GET'])
def SubmitAcceptedAgreements():
    return jsonify({"PrivacyPolicy": "1.1.67", "TOS": "11.05.22.2"}), 200

@app.route('/api/GetName', methods=['POST', 'GET'])
def GetName():
    return jsonify({"result": f"GORILLA{random.randint(1000,9999)}"})

@app.route("/api/ReturnMyOculusHashV2", methods=["POST"])
def returnmyoculushashv2():
    data = get_json_safe()
    if data is None:
        return jsonify({}), 400
    return ReturnFunctionJson(data, "ReturnMyOculusHash")

@app.route("/api/ReturnCurrentVersionV2", methods=["POST", "GET"])
def returncurrentversionv2():
    data = get_json_safe()
    if data is None:
        return jsonify({}), 400
    return ReturnFunctionJson(data, "ReturnCurrentVersion")

@app.route("/api/TryDistributeCurrencyV2", methods=["POST"])
def TryDistributeCurrencyV2():
    if request.method != "POST":
        return "", 404
    rjson = get_json_safe()
    if rjson is None:
        return "", 400

    sr_a_day = 500
    current_player_id = rjson.get("CallerEntityProfile", {}).get("Lineage", {}).get("MasterPlayerAccountId")

    get_data_response = requests.post(
        f"https://{settings.TitleId}.playfabapi.com/Server/GetUserReadOnlyData",
        headers=settings.GetAuthHeaders(),
        json={
            "PlayFabId": current_player_id,
            "Keys": ["DailyLogin"]
        }
    )

    daily_login_value = get_data_response.json().get("data", {}).get("Data", {}).get("DailyLogin", {}).get("Value", None)
    last_login_date = None
    if daily_login_value:
        try:
            last_login_date = datetime.fromisoformat(daily_login_value.replace("Z", "+00:00")).astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        except Exception:
            last_login_date = None

    if not last_login_date or last_login_date < datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=timezone.utc):
        requests.post(
            f"https://{settings.TitleId}.playfabapi.com/Server/AddUserVirtualCurrency",
            headers=settings.GetAuthHeaders(),
            json={
                "PlayFabId": current_player_id,
                "VirtualCurrency": "SR",
                "Amount": sr_a_day
            }
        )

        requests.post(
            f"https://{settings.TitleId}.playfabapi.com/Server/UpdateUserReadOnlyData",
            headers=settings.GetAuthHeaders(),
            json={
                "PlayFabId": current_player_id,
                "Data": {
                    "DailyLogin": datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=timezone.utc).isoformat()
                }
            }
        )

    return "", 200

@app.route("/api/BroadCastMyRoomV2", methods=["POST", "GET"])
def broadcastmyroomv2():
    data = get_json_safe()
    if data is None:
        return jsonify({}), 400
    return ReturnFunctionJson(data, "BroadCastMyRoom", data.get("FunctionParameter", {}))

@app.route("/api/ShouldUserAutomutePlayer", methods=["POST", "GET"])
def shoulduserautomuteplayer():
    return jsonify(muteCache)
if __name__ == "__main__":
    def _periodic_cleanup():
        while True:
            time.sleep(30)
            _cleanup_expired()
    t = threading.Thread(target=_periodic_cleanup, daemon=True)
    t.start()

    app.run("0.0.0.0", 8080)
