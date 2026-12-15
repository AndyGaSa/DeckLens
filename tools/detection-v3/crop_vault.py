"""Private, local-only storage prototype for explicitly contributed crops."""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import re
import secrets

from PIL import Image, ImageOps

TOKEN=re.compile(r"[a-zA-Z0-9_-]{1,120}")
HEX=re.compile(r"[a-f0-9]{64}")


def now():
    return datetime.now(timezone.utc)


def utc(value):
    t=datetime.fromisoformat(value)
    if t.utcoffset()!=timedelta():
        raise ValueError("use ISO 8601 UTC timestamps")
    return t


def approval(value, scope, digest, at):
    if (not isinstance(value,dict) or value.get("affirmative") is not True
            or value.get("scope")!=scope or value.get("accepted_sha256")!=digest):
        raise ValueError(f"separate exact-byte consent needed: {scope}")
    ref=value.get("ref","")
    if not isinstance(ref,str) or not TOKEN.fullmatch(ref):raise ValueError("invalid private receipt reference")
    start, end=utc(value["issued_at"]),utc(value["expires_at"])
    if not start<=at<end<=start+timedelta(days=90):raise ValueError("expired or overlong consent")
    return ref,end


def store_crop(vault, source, permission, *, at=None):
    """No training permission is inferred from consent to store or review."""
    at=at or now()
    digest=hashlib.sha256(source).hexdigest()
    permitted=permission.get("storage")
    ref,end=approval(permitted,"store_crop",digest,at)
    if permission.get("cropped_and_previewed") is not True:
        raise ValueError("explicit crop-only preview approval is required")
    with Image.open(BytesIO(source)) as im:
        if im.width*im.height>16000000:raise ValueError("oversized crop")
        im=ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((1400,1400),Image.Resampling.LANCZOS)
        cleaned=BytesIO()
        Image.frombytes("RGB",im.size,im.tobytes()).save(cleaned,format="JPEG",quality=92)
    value=cleaned.getvalue()
    clean_digest=hashlib.sha256(value).hexdigest()
    vault.mkdir(parents=True,exist_ok=True,mode=0o700)
    if vault.is_symlink() or vault.stat().st_mode & 0o077:
        raise ValueError("private vault must have mode 0700, not be a link")
    for p in vault.glob("*.json"):
        if not p.is_symlink() and json.loads(p.read_bytes()).get("sha256")==clean_digest:
            raise ValueError("duplicate crop; do not extend retention by reingestion")
    entry_id=secrets.token_hex(16)
    metadata=dict(id=entry_id,source_sha256=digest,sha256=clean_digest,storage_ref=ref,
                  delete_after=end.isoformat(),training_authorized=False,verified_by_person=False)
    for ext,data in ((".jpg",value),(".json",(json.dumps(metadata)+"\n").encode())):
        dest=vault/(entry_id+ext)
        fd=os.open(dest,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,"wb") as file:file.write(data)
    return metadata


def may_train(row, permit, human_label, *, at=None):
    at=at or now()
    if utc(row["delete_after"])<=at:return False
    try:
        ref,_=approval(permit,"train_from_crop",row["sha256"],at)
        if ref==row["storage_ref"]:return False
        return (human_label.get("sha256")==row["sha256"]
                and human_label.get("verified_by_person") is True
                and type(human_label.get("visible_quantity")) is int
                and 1<=human_label["visible_quantity"]<=99
                and human_label.get("holdout") is False
                and isinstance(human_label.get("player_group"),str)
                and bool(TOKEN.fullmatch(human_label["player_group"]))
                and isinstance(human_label.get("photo_family"),str)
                and bool(TOKEN.fullmatch(human_label["photo_family"])))
    except (ValueError,TypeError,KeyError):
        return False


def purge(vault, withdrawn, *, apply=False, at=None):
    at=at or now()
    result=[]
    if not vault.exists():return result
    if vault.is_symlink() or vault.stat().st_mode & 0o077:raise ValueError("invalid private vault")
    for meta in sorted(vault.glob("*.json")):
        if meta.is_symlink() or not re.fullmatch(r"[a-f0-9]{32}",meta.stem):continue
        row=json.loads(meta.read_bytes())
        if row.get("id")!=meta.stem:raise ValueError("inconsistent receipt ID")
        if utc(row["delete_after"])<=at or set(row[k] for k in ("id","storage_ref","sha256","source_sha256")) & withdrawn:
            result.append(meta.stem)
            if apply:
                meta.with_suffix(".jpg").unlink(missing_ok=True)
                meta.unlink()
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--vault",type=Path,required=True)
    s=p.add_subparsers(dest="action",required=True)
    add=s.add_parser("store");add.add_argument("--crop",type=Path,required=True);add.add_argument("--permission",type=Path,required=True)
    clean=s.add_parser("purge");clean.add_argument("--withdrawals",type=Path);clean.add_argument("--apply",action="store_true")
    a=p.parse_args()
    if a.action=="store":
        result=store_crop(a.vault,a.crop.read_bytes(),json.loads(a.permission.read_text()))
    else:
        withdrawn=json.loads(a.withdrawals.read_text()) if a.withdrawals else []
        if not isinstance(withdrawn,list) or not all(isinstance(x,str) and TOKEN.fullmatch(x) for x in withdrawn):
            p.error("withdrawals must be a list of private receipt identifiers or SHA-256")
        result={"deleted" if a.apply else "eligible_for_deletion":purge(a.vault,set(withdrawn),apply=a.apply)}
    print(json.dumps(result,indent=2))
