"""Standalone DreameHome cloud and MQTT protocol client.

Adapted from Tasshack/dreame-vacuum (MIT License) for standalone use with
DreameHome non-vacuum appliances such as the Dreame DD20 dehumidifier.
"""

from __future__ import annotations

import base64
import errno
import gzip
import hashlib
import hmac
import json
import logging
import os
import queue
import random
import socket
import ssl
import struct
from threading import Event, Lock, Thread
import time
from time import sleep
from typing import Any, Callable, Final
from urllib.parse import quote, urlsplit
import warnings
import zlib

import certifi
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad
from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, padding, x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM, ChaCha20Poly1305
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from cryptography.utils import CryptographyDeprecationWarning
from cryptography.x509.verification import PolicyBuilder, Store
from OpenSSL.crypto import X509, X509Store, X509StoreContext
import paho.mqtt
from paho.mqtt.client import Client

_LOGGER = logging.getLogger(__name__)

DREAME_STRINGS: Final = (
    "H4sIAAAAAAAC/41U23LiOBD9FSpVQ81uLcYy4eJN8UDCMDCzCRtuAbamKCEJW4ksOZaAwNevWjYJzFN4MH36pu6jbv135XFlPJoxnDDPMBJf/XWFakGjaf9HnYNY3H3ZJOOfafPL5NWqus5xNU5wZmKVsGrgIS8sfeX/xkqymxIfjkuo5V176KY0Jliwas3z/T9s5C3WnJSW/R9i8YTEPOjtSX/xNnzpPc6TUfDYTztT1FvOZDwcdqO2DfDdzwraYLPVVkiwNiybcmrlNZe0qxLMpQVpplKWmYMVbTcDsJdTrPVeZRRSVfP+Knhr4qpyX6NeGIRiQpjWqxPM2CZjOn7H7C3lVrHiuTHiCgTDJJZm5QopUm81yyr28LwEQFBhjt4bKCwUGwyRbMcJs4Lg2swCsMuNyg3Dyd0gB8qQQkpxhhNd+DscQXSiKBOuOmLb1R8l2dMqRCXAIJP0TiUJPlW04QJC4U9a14JCiDWHFGBsj1AZEBox03WFdvOq9W/4jFqLpkBDJ2ISCgSdyvgRm3PaKo42oqSFplKch9NUcOIcq8/aeaer4nS1l0JhOs1Erhhqjeil1g1xona4AiPs5V3fW3w2qcgLvOvPTKpLZjK13dlezvJNctVFSv9zw18FpivrjNOIVWEEqo5WDjz28rv49m3yrI/bP+eD+lH29QB65dGbSF73y19N9bSc9qCne+oHz4fR63G7QY+3448LSJi7DrJr49WHNhPkA6QamJdsD9fII3clPGF2PJMU1t4P/IZfczuHrFSv13LRquo1mE/1EhuTVm2DgQemriXC9oj80ldqxb+5gmbXT2GwmIUx6Xcas2f6z9p/UJMeuaYv8e1jrddfRG1YyhuC5Q7rPtaxg3u2jsQ72nHN7QQO6EkTZbByMC7t02qXNbF738ZClFOBzUZlSbvz0B0NB92yc7TLrbbSlIFxmHPIU3aq7OBkgWX0W/KLF+DTJ1xEQUba/7Gj86UgIifiYX7r33+fNai/R5PjqH//PWzgvSOiYDG8ILFQNi6U9dOTiNw3Vu4dOK2S3eXILaGx3eiNHV4miaJcRmdOlyrJSLGb8A6ml+ZNgDBtXrN6iBsIoTVDtEX8ALFGfd0KEQlwYNWNJl6vW6TO/GbI/JAFpIVbtVoIc5e8GnP163+JjsKlZAYAAA=="
)

DREAME_CLIENT_ROOT_CA: Final = b"""-----BEGIN CERTIFICATE-----
MIIDDzCCAfegAwIBAgIJAPvMK3fFXUEgMA0GCSqGSIb3DQEBCwUAMB0xGzAZBgNV
BAMMEkdsb2JhbFNpZ24gUm9vdCBDQTAgFw02OTEyMzExNjAwMDBaGA8yOTY5MDUw
MjE2MDAwMFowHTEbMBkGA1UEAwwSR2xvYmFsU2lnbiBSb290IENBMIIBIjANBgkq
hkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAtdVI+1rZpIpB8YlmnzWFnvJyGzlBbxEh
RwgSanox6OypwX27htEFFJzMxz5YGv9nABm3b3SUB+0zcAkJYw/Q9lZoT1w0m9Cr
5KJMxofpD8JjsZWFE5hvJ5NIyRS4tOgimGsIfvHGMzihZ9sLnq7kBtX7u5hIv/A5
eSvifaroS2NombTFMQrV6ZNIvpFALbMUbp02+mexm7P59c7OzJVupQAWJSFOepIu
UwhyYLe1oR/HTiKcIuzDSp49QxhSNYuLpSUOYo/YU4GTMoKEhXD7u+AyeOzuHrnV
H7+/U7TlXFtMkyt+ZwQw+s8+/jzi4v9jG5XL82uVbr2FN0EC0PEhrwIDAQABo1Aw
TjAdBgNVHQ4EFgQUQXiLQz2aun8vl2Hy1RCja8nZ4qMwHwYDVR0jBBgwFoAUQXiL
Qz2aun8vl2Hy1RCja8nZ4qMwDAYDVR0TBAUwAwEB/zANBgkqhkiG9w0BAQsFAAOC
AQEAaAuVj1RNRRXfV7wk2VtLr6aKPoi7mlG9OSijHxAbmwV1KMyGR6gUpqToBpe/
xQN+AjJK1Unex0hkN7+RZhpe8ajWqtniZ+oq9Xd+be0JW2KqZmA18r5arJj4DiCt
Asa557/RNxuiIMc/uwvPtVq2C9uPX562esS02e2bRODH+l+aKcFzeCKotccJGej7
NrfwypYpmoqrwko/4pe9cMBc3O1CLl2ZYy+YreHMFitmL6xGnC4a6HuTcZgK/ntj
zewB8u+e2dMQwnBclahtLtb8oMmCHCWlgMTVU1MrjlWldvULalpMnIE5gsHKNXeC
z0PJitlGIfun4TuQQhVCf5B2aA==
-----END CERTIFICATE-----
"""


class DreameAuthError(Exception):
    """Raised when DreameHome authentication fails due to invalid credentials."""


class DreameCloudError(Exception):
    """Raised when a DreameHome cloud request fails."""


class RestartableTimer:
    """Thread-safe timer that can be restarted or cancelled cleanly."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._event = Event()
        self._thread: Thread | None = None
        self._deadline: float | None = None
        self._function: Callable[..., Any] | None = None
        self._args: tuple[Any, ...] = ()
        self._generation = 0
        self._stopped = False

    def start(self, delay: float, function: Callable[..., Any], args: tuple[Any, ...] | None = None) -> None:
        with self._lock:
            if self._stopped:
                return
            self._deadline = time.monotonic() + delay
            self._function = function
            self._args = args or ()
            self._generation += 1
            if self._thread is None or not self._thread.is_alive():
                self._thread = Thread(target=self._run, daemon=True)
                self._thread.start()
        self._event.set()

    def cancel(self) -> None:
        with self._lock:
            self._deadline = None
            self._function = None
            self._args = ()
            self._generation += 1
        self._event.set()

    def stop(self) -> None:
        with self._lock:
            self._stopped = True
            self._deadline = None
            self._function = None
            self._args = ()
            self._generation += 1
        self._event.set()

    def _run(self) -> None:
        while True:
            with self._lock:
                if self._stopped:
                    return
                deadline = self._deadline
                generation = self._generation

            if deadline is None:
                self._event.wait()
                self._event.clear()
                continue

            remaining = deadline - time.monotonic()
            if remaining > 0:
                woken = self._event.wait(remaining)
                self._event.clear()
                if woken:
                    continue

            with self._lock:
                if self._stopped or self._generation != generation or self._deadline is None:
                    continue
                function = self._function
                args = self._args
                self._deadline = None
                self._function = None
                self._args = ()

            if function is not None:
                try:
                    function(*args)
                except Exception:
                    _LOGGER.debug("RestartableTimer callback error", exc_info=True)


class DreameTLSSocket:
    """Custom TLS 1.2/1.3 socket handling Dreame's private CA and handshake profile."""

    _store = None
    _store_lock = Lock()

    @staticmethod
    def _expand_label(secret: bytes, label: bytes, context: bytes, length: int, h: Any) -> bytes:
        lbl = b"tls13 " + label
        info = struct.pack("!H", length) + bytes([len(lbl)]) + lbl + bytes([len(context)]) + context
        out = b""
        t = b""
        i = 1
        while len(out) < length:
            t = hmac.new(secret, t + info + bytes([i]), h).digest()
            out += t
            i += 1
        return out[:length]

    @staticmethod
    def _prf(secret: bytes, label: bytes, seed: bytes, length: int, h: Any) -> bytes:
        seed = label + seed
        a = seed
        out = b""
        while len(out) < length:
            a = hmac.new(secret, a, h).digest()
            out += hmac.new(secret, a + seed, h).digest()
        return out[:length]

    def _verify_chain(self, body: bytes, tls13: bool) -> Any:
        chain = []
        try:
            i = 1 + body[0] if tls13 else 0
            end = i + 3 + int.from_bytes(body[i : i + 3], "big")
            i += 3
            while i < end:
                n = int.from_bytes(body[i : i + 3], "big")
                chain.append(x509.load_der_x509_certificate(body[i + 3 : i + 3 + n]))
                i += 3 + n
                if tls13:
                    i += 2 + int.from_bytes(body[i : i + 2], "big")
            if self._private_ca:
                store = X509Store()
                store.add_cert(X509.from_cryptography(x509.load_pem_x509_certificate(DREAME_CLIENT_ROOT_CA)))
                try:
                    X509StoreContext(
                        store,
                        X509.from_cryptography(chain[0]),
                        [X509.from_cryptography(c) for c in chain[1:]],
                    ).verify_certificate()
                    return chain[0].public_key()
                except Exception:
                    pass
            cls = type(self)
            with cls._store_lock:
                if cls._store is None:
                    certs = []
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore", CryptographyDeprecationWarning)
                        for der in ssl.create_default_context(cafile=certifi.where()).get_ca_certs(True):
                            try:
                                certs.append(x509.load_der_x509_certificate(der))
                            except ValueError:
                                pass
                    cls._store = Store(certs)
            policy = PolicyBuilder().store(cls._store)
            policy.build_server_verifier(x509.DNSName(self._sni)).verify(chain[0], chain[1:])
            return chain[0].public_key()
        except Exception as ex:
            leaf = ""
            if chain:
                subject, issuer = chain[0].subject.rfc4514_string(), chain[0].issuer.rfc4514_string()
                leaf = f" (server certificate {subject}, issuer {issuer})"
            raise ConnectionError(f"certificate verify failed: {ex}{leaf}") from ex

    @staticmethod
    def _verify_signature(key: Any, scheme: int, signature: bytes, data: bytes) -> None:
        try:
            if scheme in (0x0804, 0x0805, 0x0806):
                h = {0x0804: hashes.SHA256, 0x0805: hashes.SHA384, 0x0806: hashes.SHA512}[scheme]()
                key.verify(signature, data, padding.PSS(padding.MGF1(h), h.digest_size), h)
            elif scheme in (0x0201, 0x0401, 0x0501, 0x0601):
                h = {2: hashes.SHA1, 4: hashes.SHA256, 5: hashes.SHA384, 6: hashes.SHA512}[scheme >> 8]()
                key.verify(signature, data, padding.PKCS1v15(), h)
            elif scheme in (0x0403, 0x0503):
                key.verify(signature, data, ec.ECDSA(hashes.SHA256() if scheme == 0x0403 else hashes.SHA384()))
            else:
                raise ValueError(f"unexpected signature scheme {scheme:#06x}")
        except Exception as ex:
            raise ConnectionError(f"server signature verify failed: {ex}") from ex

    def __init__(self, host: str, port: int, server_name: str, timeout: float, strings: list[str], private_ca: bool = False) -> None:
        self._host = host
        self._port = port
        self._sni = server_name
        self._private_ca = private_ca
        self._timeout = timeout
        self._strings = strings
        self._sock: socket.socket | None = None
        self._rbuf = b""
        self._appbuf = b""
        self._tls12 = False
        self.keep_alive = 8.0
        self.last_used = 0.0

    def __getattr__(self, name: str) -> Any:
        return getattr(self._sock, name)

    def _read_record(self) -> tuple[int, bytes]:
        assert self._sock is not None
        while len(self._rbuf) < 5:
            d = self._sock.recv(65536)
            if not d:
                raise ConnectionError("connection closed during handshake")
            self._rbuf += d
        ln = (self._rbuf[3] << 8) | self._rbuf[4]
        while len(self._rbuf) < 5 + ln:
            d = self._sock.recv(65536)
            if not d:
                raise ConnectionError("connection closed during handshake")
            self._rbuf += d
        typ = self._rbuf[0]
        body = self._rbuf[5 : 5 + ln]
        self._rbuf = self._rbuf[5 + ln :]
        return typ, body

    def connect(self) -> DreameTLSSocket:
        self._sock = socket.create_connection((self._host, self._port), timeout=self._timeout)
        self._sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        try:
            self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
            for opt, val in (("TCP_KEEPIDLE", 60), ("TCP_KEEPINTVL", 15), ("TCP_KEEPCNT", 4)):
                if hasattr(socket, opt):
                    self._sock.setsockopt(socket.IPPROTO_TCP, getattr(socket, opt), val)
        except OSError:
            pass

        priv = x25519.X25519PrivateKey.generate()
        pub = priv.public_key().public_bytes_raw()
        ext = b""
        sni = self._sni.encode("idna") if self._sni else b""
        sni_list = struct.pack("!BH", 0, len(sni)) + sni
        ext += struct.pack("!HH", 0, len(sni_list) + 2) + struct.pack("!H", len(sni_list)) + sni_list
        ext += struct.pack("!HH", 23, 0)
        ext += struct.pack("!HH", 65281, 1) + b"\x00"
        g = b"".join(struct.pack("!H", x) for x in [0x001D, 0x0017, 0x0018])
        ext += struct.pack("!HH", 10, len(g) + 2) + struct.pack("!H", len(g)) + g
        ext += struct.pack("!HH", 11, 2) + b"\x01\x00"
        ext += struct.pack("!HH", 35, 0)
        sa = b"".join(
            struct.pack("!H", x) for x in [0x0403, 0x0804, 0x0401, 0x0503, 0x0805, 0x0501, 0x0806, 0x0601, 0x0201]
        )
        ext += struct.pack("!HH", 13, len(sa) + 2) + struct.pack("!H", len(sa)) + sa
        ks = struct.pack("!HH", 0x001D, len(pub)) + pub
        ext += struct.pack("!HH", 51, len(ks) + 2) + struct.pack("!H", len(ks)) + ks
        ext += struct.pack("!HH", 45, 2) + b"\x01\x01"
        ext += struct.pack("!HH", 43, 5) + b"\x04\x03\x04\x03\x03"
        chbody = b"\x03\x03" + os.urandom(32) + bytes([32]) + os.urandom(32)
        cs = b"".join(
            struct.pack("!H", c)
            for c in [
                0x1303, 0x1301, 0x1302, 0xCCA9, 0xCCA8, 0xC02B, 0xC02F, 0xC02C,
                0xC030, 0xC009, 0xC013, 0xC00A, 0xC014, 0x009C, 0x009D, 0x002F, 0x0035,
            ]
        )
        chbody += struct.pack("!H", len(cs)) + cs + b"\x01\x00"
        msg_len = 4 + len(chbody) + 2 + len(ext)
        if 256 <= msg_len < 512:
            need = max(0, 512 - msg_len - 4)
            ext += struct.pack("!HH", 21, need) + b"\x00" * need
        chbody += struct.pack("!H", len(ext)) + ext
        ch = struct.pack("!B", 1) + struct.pack("!I", len(chbody))[1:] + chbody
        self._client_random = ch[6:38]
        transcript = ch
        self._sock.sendall(b"\x16\x03\x01" + struct.pack("!H", len(ch)) + ch)

        typ, sh = self._read_record()
        while typ == 20:
            typ, sh = self._read_record()
        if typ == 21:
            raise ConnectionError(f"server sent alert {sh[1]}" if len(sh) >= 2 else "server sent alert")
        if typ != 22 or not sh or sh[0] != 2:
            raise ConnectionError("expected ServerHello")

        i = 6 + 32
        sidlen = sh[i]
        i += 1 + sidlen
        self._cipher = (sh[i] << 8) | sh[i + 1]
        i += 3
        extlen = (sh[i] << 8) | sh[i + 1]
        i += 2
        end = i + extlen
        srv_pub = None
        self._ems = False
        is_hrr = sh[6:38] == bytes.fromhex(self._strings[89])
        while i + 4 <= end:
            et = (sh[i] << 8) | sh[i + 1]
            el = (sh[i + 2] << 8) | sh[i + 3]
            ed = sh[i + 4 : i + 4 + el]
            i += 4 + el
            if et == 51 and len(ed) >= 4:
                kl = (ed[2] << 8) | ed[3]
                srv_pub = ed[4 : 4 + kl]
            elif et == 23:
                self._ems = True
        if is_hrr:
            raise ConnectionError("server requested retry")
        if srv_pub is None:
            return self._handshake_tls12(transcript, sh)

        self._h = hashlib.sha384 if self._cipher == 0x1302 else hashlib.sha256
        self._hlen = 48 if self._cipher == 0x1302 else 32
        self._keylen = 16 if self._cipher == 0x1301 else 32
        h, hlen = self._h, self._hlen
        transcript += sh
        shared = priv.exchange(x25519.X25519PublicKey.from_public_bytes(srv_pub))
        zero = b"\x00" * hlen
        early = hmac.new(zero, zero, h).digest()
        derived = self._expand_label(early, b"derived", h(b"").digest(), hlen, h)
        hs_secret = hmac.new(derived, shared, h).digest()
        c_hs = self._expand_label(hs_secret, b"c hs traffic", h(transcript).digest(), hlen, h)
        s_hs = self._expand_label(hs_secret, b"s hs traffic", h(transcript).digest(), hlen, h)
        c_hs_key = self._expand_label(c_hs, b"key", b"", self._keylen, h)
        c_hs_iv = self._expand_label(c_hs, b"iv", b"", 12, h)
        s_hs_key = self._expand_label(s_hs, b"key", b"", self._keylen, h)
        s_hs_iv = self._expand_label(s_hs, b"iv", b"", 12, h)

        sseq = 0
        buf = b""
        got_fin = False
        cert_key = None
        cert_verified = False
        while not got_fin:
            typ, body = self._read_record()
            if typ == 20:
                continue
            if typ == 21:
                raise ConnectionError(f"server sent alert {body[1]}" if len(body) >= 2 else "server sent alert")
            aad = bytes([typ]) + b"\x03\x03" + struct.pack("!H", len(body))
            nonce = bytes(a ^ b for a, b in zip(s_hs_iv, b"\x00\x00\x00\x00" + struct.pack("!Q", sseq)))
            cipher = ChaCha20Poly1305(s_hs_key) if self._cipher == 0x1303 else AESGCM(s_hs_key)
            pt = cipher.decrypt(nonce, body, aad)
            sseq += 1
            pt = pt.rstrip(b"\x00")
            if not pt or pt[-1] != 22:
                continue
            buf += pt[:-1]
            while len(buf) >= 4:
                mlen = (buf[1] << 16) | (buf[2] << 8) | buf[3]
                if len(buf) < 4 + mlen:
                    break
                msg = buf[: 4 + mlen]
                buf = buf[4 + mlen :]
                if msg[0] == 11:
                    cert_key = self._verify_chain(msg[4:], True)
                elif msg[0] == 15 and cert_key is not None:
                    scheme = (msg[4] << 8) | msg[5]
                    if scheme not in (0x0403, 0x0503, 0x0804, 0x0805, 0x0806):
                        raise ConnectionError(f"signature scheme {scheme:#06x} not allowed in TLS 1.3")
                    sig = msg[8 : 8 + ((msg[6] << 8) | msg[7])]
                    content = b" " * 64 + b"TLS 1.3, server CertificateVerify\x00" + h(transcript).digest()
                    self._verify_signature(cert_key, scheme, sig, content)
                    cert_verified = True
                elif msg[0] == 20:
                    sfk = self._expand_label(s_hs, b"finished", b"", hlen, h)
                    expected = hmac.new(sfk, h(transcript).digest(), h).digest()
                    if not cert_verified or not hmac.compare_digest(msg[4:], expected):
                        raise ConnectionError("server Finished verify failed")
                transcript += msg
                if msg[0] == 20:
                    got_fin = True
                    break

        fk = self._expand_label(c_hs, b"finished", b"", hlen, h)
        vd = hmac.new(fk, h(transcript).digest(), h).digest()
        fin = struct.pack("!B", 20) + struct.pack("!I", len(vd))[1:] + vd
        self._sock.sendall(b"\x14\x03\x03\x00\x01\x01")
        inner = fin + b"\x16"
        aad = b"\x17\x03\x03" + struct.pack("!H", len(inner) + 16)
        nonce = bytes(a ^ b for a, b in zip(c_hs_iv, b"\x00\x00\x00\x00" + struct.pack("!Q", 0)))
        cipher = ChaCha20Poly1305(c_hs_key) if self._cipher == 0x1303 else AESGCM(c_hs_key)
        ct = cipher.encrypt(nonce, inner, aad)
        self._sock.sendall(b"\x17\x03\x03" + struct.pack("!H", len(ct)) + ct)

        derived2 = self._expand_label(hs_secret, b"derived", h(b"").digest(), hlen, h)
        master = hmac.new(derived2, zero, h).digest()
        self._c_ap = self._expand_label(master, b"c ap traffic", h(transcript).digest(), hlen, h)
        self._s_ap = self._expand_label(master, b"s ap traffic", h(transcript).digest(), hlen, h)
        self._c_key = self._expand_label(self._c_ap, b"key", b"", self._keylen, h)
        self._c_iv = self._expand_label(self._c_ap, b"iv", b"", 12, h)
        self._s_key = self._expand_label(self._s_ap, b"key", b"", self._keylen, h)
        self._s_iv = self._expand_label(self._s_ap, b"iv", b"", 12, h)
        self._cseq = 0
        self._sseq = 0
        return self

    def _handshake_tls12(self, transcript: bytes, sh: bytes) -> DreameTLSSocket:
        assert self._sock is not None
        self._tls12 = True
        server_random = sh[6:38]
        if server_random[-8:-1] == b"DOWNGRD":
            raise ConnectionError("TLS downgrade detected")
        ske = None
        cert_key = None
        got_shd = False
        buf = sh
        while not got_shd:
            while len(buf) >= 4:
                mlen = (buf[1] << 16) | (buf[2] << 8) | buf[3]
                if len(buf) < 4 + mlen:
                    break
                msg = buf[: 4 + mlen]
                buf = buf[4 + mlen :]
                transcript += msg
                if msg[0] == 11:
                    cert_key = self._verify_chain(msg[4:], False)
                elif msg[0] == 12:
                    ske = msg[4 : 4 + mlen]
                elif msg[0] == 14:
                    got_shd = True
                    break
            if got_shd:
                break
            typ, body = self._read_record()
            if typ == 21:
                raise ConnectionError(f"server sent alert {body[1]}" if len(body) >= 2 else "server sent alert")
            if typ != 22:
                continue
            buf += body

        if ske is None or cert_key is None:
            raise ConnectionError("no ServerKeyExchange or Certificate")
        named_curve = (ske[1] << 8) | ske[2]
        pk_len = ske[3]
        server_pub = ske[4 : 4 + pk_len]
        sig_at = 4 + pk_len
        sig = ske[sig_at + 4 : sig_at + 4 + ((ske[sig_at + 2] << 8) | ske[sig_at + 3])]
        self._verify_signature(
            cert_key,
            (ske[sig_at] << 8) | ske[sig_at + 1],
            sig,
            self._client_random + server_random + ske[:sig_at],
        )
        if named_curve == 0x001D:
            my = x25519.X25519PrivateKey.generate()
            my_pub = my.public_key().public_bytes_raw()
            shared = my.exchange(x25519.X25519PublicKey.from_public_bytes(server_pub))
        else:
            curve = {0x0017: ec.SECP256R1(), 0x0018: ec.SECP384R1(), 0x0019: ec.SECP521R1()}[named_curve]
            my = ec.generate_private_key(curve)
            my_pub = my.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
            shared = my.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(curve, server_pub))
        self._h = hashlib.sha384 if self._cipher in (0xC030, 0xC02C, 0xC024, 0xC028, 0x009F, 0x006B) else hashlib.sha256
        ph = self._h
        self._keylen = 32 if self._cipher in (0xC030, 0xC02C, 0x009D, 0xCCA8, 0xCCA9, 0x1302, 0x1303) else 16
        keylen = self._keylen
        cke_body = bytes([len(my_pub)]) + my_pub
        cke = bytes([16]) + struct.pack("!I", len(cke_body))[1:] + cke_body
        transcript += cke
        if self._ems:
            master = self._prf(shared, b"extended master secret", ph(transcript).digest(), 48, ph)
        else:
            master = self._prf(shared, b"master secret", self._client_random + server_random, 48, ph)
        ivlen = 12 if self._cipher in (0xCCA8, 0xCCA9) else 4
        kb = self._prf(master, b"key expansion", server_random + self._client_random, 2 * keylen + 2 * ivlen, ph)
        self._c_key = kb[0:keylen]
        self._s_key = kb[keylen : 2 * keylen]
        self._c_iv = kb[2 * keylen : 2 * keylen + ivlen]
        self._s_iv = kb[2 * keylen + ivlen : 2 * keylen + 2 * ivlen]
        self._cseq = 0
        self._sseq = 0
        self._sock.sendall(b"\x16\x03\x03" + struct.pack("!H", len(cke)) + cke)
        self._sock.sendall(b"\x14\x03\x03\x00\x01\x01")
        vd = self._prf(master, b"client finished", ph(transcript).digest(), 12, ph)
        fin = bytes([20]) + struct.pack("!I", len(vd))[1:] + vd
        transcript += fin
        enc = self._encrypt12(22, fin)
        self._sock.sendall(b"\x16\x03\x03" + struct.pack("!H", len(enc)) + enc)
        ccs_seen = False
        while True:
            typ, body = self._read_record()
            if typ == 20:
                ccs_seen = True
                continue
            if typ == 21:
                raise ConnectionError("alert")
            if typ == 22:
                if ccs_seen:
                    svd = self._prf(master, b"server finished", ph(transcript).digest(), 12, ph)
                    if not hmac.compare_digest(self._decrypt12(22, body), b"\x14\x00\x00\x0c" + svd):
                        raise ConnectionError("server Finished verify failed")
                    break
                transcript += body
                continue
        return self

    def _encrypt12(self, content_type: int, plaintext: bytes) -> bytes:
        chacha = self._cipher in (0xCCA8, 0xCCA9)
        cipher = ChaCha20Poly1305(self._c_key) if chacha else AESGCM(self._c_key)
        aad = struct.pack("!Q", self._cseq) + bytes([content_type]) + b"\x03\x03" + struct.pack("!H", len(plaintext))
        if chacha:
            nonce = bytes(a ^ b for a, b in zip(self._c_iv, b"\x00\x00\x00\x00" + struct.pack("!Q", self._cseq)))
            ct = cipher.encrypt(nonce, plaintext, aad)
            self._cseq += 1
            return ct
        explicit = struct.pack("!Q", self._cseq)
        ct = cipher.encrypt(self._c_iv + explicit, plaintext, aad)
        self._cseq += 1
        return explicit + ct

    def _decrypt12(self, content_type: int, body: bytes) -> bytes:
        chacha = self._cipher in (0xCCA8, 0xCCA9)
        cipher = ChaCha20Poly1305(self._s_key) if chacha else AESGCM(self._s_key)
        if chacha:
            nonce = bytes(a ^ b for a, b in zip(self._s_iv, b"\x00\x00\x00\x00" + struct.pack("!Q", self._sseq)))
            aad = struct.pack("!Q", self._sseq) + bytes([content_type]) + b"\x03\x03" + struct.pack("!H", len(body) - 16)
            pt = cipher.decrypt(nonce, body, aad)
            self._sseq += 1
            return pt
        explicit = body[:8]
        ct = body[8:]
        aad = struct.pack("!Q", self._sseq) + bytes([content_type]) + b"\x03\x03" + struct.pack("!H", len(ct) - 16)
        pt = cipher.decrypt(self._s_iv + explicit, ct, aad)
        self._sseq += 1
        return pt

    def send(self, data: bytes) -> int:
        assert self._sock is not None
        data = bytes(data)
        total = 0
        while data:
            chunk = data[:16384]
            data = data[16384:]
            if self._tls12:
                enc = self._encrypt12(23, chunk)
            else:
                inner = chunk + b"\x17"
                aad = b"\x17\x03\x03" + struct.pack("!H", len(inner) + 16)
                nonce = bytes(a ^ b for a, b in zip(self._c_iv, b"\x00\x00\x00\x00" + struct.pack("!Q", self._cseq)))
                cipher = ChaCha20Poly1305(self._c_key) if self._cipher == 0x1303 else AESGCM(self._c_key)
                enc = cipher.encrypt(nonce, inner, aad)
                self._cseq += 1
            self._sock.sendall(b"\x17\x03\x03" + struct.pack("!H", len(enc)) + enc)
            total += len(chunk)
        return total

    sendall = send

    def _fill_once(self) -> bool:
        assert self._sock is not None
        try:
            d = self._sock.recv(65536)
        except BlockingIOError:
            return False
        except OSError as ex:
            if ex.errno in (errno.EAGAIN, errno.EWOULDBLOCK):
                return False
            raise
        if not d:
            raise ConnectionError("connection closed")
        self._rbuf += d
        processed = False
        while len(self._rbuf) >= 5:
            ln = (self._rbuf[3] << 8) | self._rbuf[4]
            if len(self._rbuf) < 5 + ln:
                break
            typ = self._rbuf[0]
            body = self._rbuf[5 : 5 + ln]
            self._rbuf = self._rbuf[5 + ln :]
            processed = True
            if typ == 20:
                continue
            if typ == 21:
                raise ConnectionError("tls alert")
            if self._tls12:
                pt = self._decrypt12(typ, body)
                if typ == 23:
                    self._appbuf += pt
                continue
            aad = bytes([typ]) + b"\x03\x03" + struct.pack("!H", len(body))
            nonce = bytes(a ^ b for a, b in zip(self._s_iv, b"\x00\x00\x00\x00" + struct.pack("!Q", self._sseq)))
            cipher = ChaCha20Poly1305(self._s_key) if self._cipher == 0x1303 else AESGCM(self._s_key)
            pt = cipher.decrypt(nonce, body, aad)
            self._sseq += 1
            pt = pt.rstrip(b"\x00")
            if not pt:
                continue
            it = pt[-1]
            payload = pt[:-1]
            if it == 23:
                self._appbuf += payload
            elif it == 22:
                m = payload
                while len(m) >= 4:
                    mt = m[0]
                    mlen = (m[1] << 16) | (m[2] << 8) | m[3]
                    mbody = m[4 : 4 + mlen]
                    m = m[4 + mlen :]
                    if mt == 0x18:
                        request = mbody[0] if mbody else 0
                        self._s_ap = self._expand_label(self._s_ap, b"traffic upd", b"", self._hlen, self._h)
                        self._s_key = self._expand_label(self._s_ap, b"key", b"", self._keylen, self._h)
                        self._s_iv = self._expand_label(self._s_ap, b"iv", b"", 12, self._h)
                        self._sseq = 0
                        if request == 1:
                            upd = b"\x18\x00\x00\x01\x00" + b"\x16"
                            uaad = b"\x17\x03\x03" + struct.pack("!H", len(upd) + 16)
                            unonce = bytes(
                                a ^ b for a, b in zip(self._c_iv, b"\x00\x00\x00\x00" + struct.pack("!Q", self._cseq))
                            )
                            ucipher = ChaCha20Poly1305(self._c_key) if self._cipher == 0x1303 else AESGCM(self._c_key)
                            uct = ucipher.encrypt(unonce, upd, uaad)
                            self._cseq += 1
                            self._sock.sendall(b"\x17\x03\x03" + struct.pack("!H", len(uct)) + uct)
                            self._c_ap = self._expand_label(self._c_ap, b"traffic upd", b"", self._hlen, self._h)
                            self._c_key = self._expand_label(self._c_ap, b"key", b"", self._keylen, self._h)
                            self._c_iv = self._expand_label(self._c_ap, b"iv", b"", 12, self._h)
                            self._cseq = 0
            elif it == 21:
                raise ConnectionError("tls alert")
        return processed

    def recv(self, n: int = 4096) -> bytes:
        while not self._appbuf:
            got = self._fill_once()
            if not got:
                if self._sock is not None and self._sock.gettimeout() == 0.0:
                    raise BlockingIOError(errno.EAGAIN, "no data")
                continue
        r = self._appbuf[:n]
        self._appbuf = self._appbuf[n:]
        return r

    def pending(self) -> int:
        return len(self._appbuf)


class _DreameMQTTClient(Client):
    """paho-mqtt client subclass using DreameTLSSocket for private CA support."""

    def _create_socket_connection(self) -> DreameTLSSocket:
        timeout = getattr(self, "_connect_timeout", 15) or 15
        return DreameTLSSocket(
            self._host, int(self._port), self._host, timeout, self._userdata._strings, private_ca=True
        ).connect()

    def _packet_queue(self, command: int, packet: bytes, *args: Any, **kwargs: Any) -> Any:
        if command == 0x10:
            packet = bytearray(packet)
            i = 1
            while packet[i] & 0x80:
                i += 1
            packet[i + 8] |= 0x08
        return super()._packet_queue(command, packet, *args, **kwargs)


class DreameHomeCloudProtocol:
    """DreameHome cloud REST + MQTT protocol client."""

    def __init__(
        self,
        username: str,
        password: str,
        account_type: str = "dreame",
        country: str = "eu",
        auth_key: str | None = None,
        did: str | None = None,
    ) -> None:
        self._username = username
        self._password = password
        self._account_type = account_type
        self._country = country
        self._did = did
        self._conns: dict[tuple[str, int], DreameTLSSocket] = {}
        self._http_lock = Lock()
        self._client_queue: queue.Queue[tuple[Any, ...]] = queue.Queue()
        self._client_thread: Thread | None = None
        self._id = random.randint(1, 100)
        self._reconnect_timer: RestartableTimer | None = None
        self._host: str | None = None
        self._model: str | None = None
        self._ti: str | None = None
        self._fail_count = 0
        self._connected = False
        self._client_connected = False
        self._client_connecting = False
        self._client_established = False
        self._client: _DreameMQTTClient | None = None
        self._message_callback: Callable[[dict[str, Any]], None] | None = None
        self._connected_callback: Callable[[], None] | None = None
        self._logged_in = False
        self._auth_failed = False
        self._client_key: str | None = None
        self._secondary_key = auth_key
        self._key_expire: float | None = None
        self._key: str | None = None
        self._uid: str | None = None
        self._uuid: str | None = None
        self._domain: str | None = None
        self._region: str | None = None
        self._lang: str | None = None
        self._ccode: str | None = None
        self._cid: bytes | None = None
        self._vid: str | None = None
        self._au: str | None = None
        self._ua: str | None = None
        self._vs = hashlib.md5(random.randbytes(16)).hexdigest()
        self._mt = False
        self._strings: list[str] | None = None

    def _http(
        self, method: str, url: str, headers: dict[str, str | None], body: str | bytes | None, timeout: float
    ) -> tuple[int, bytes]:
        assert self._strings is not None
        s = self._strings
        u = urlsplit(url)
        host, port = u.hostname or "", (u.port or 443)
        path = u.path or "/"
        if u.query:
            path += "?" + u.query
        host_hdr = host if port == 443 else f"{host}:{port}"
        data = body.encode("utf-8") if isinstance(body, str) else body
        key = (host, port)
        with self._http_lock:
            for _ in range(2):
                sock = self._conns.get(key)
                if sock is not None and time.monotonic() - sock.last_used > sock.keep_alive:
                    self._close_conn(key)
                    sock = None
                fresh = sock is None
                if fresh:
                    sock = DreameTLSSocket(host, port, host, timeout, s).connect()
                    sock.keep_alive = 8
                    sock.last_used = time.monotonic()
                    self._conns[key] = sock
                try:
                    sock.settimeout(timeout)
                    lines = [f"{method} {path} HTTP/1.1"]
                    host_done = cl_done = False
                    for k, v in headers.items():
                        if v is None:
                            continue
                        lk = k.lower()
                        if lk == s[83]:
                            host_done = True
                        elif lk == s[84]:
                            cl_done = True
                        lines.append(f"{k}: {v}")
                        if lk == s[88] and data is not None and not cl_done:
                            lines.append(f"{s[84]}: {len(data)}")
                            cl_done = True
                        elif lk == s[43] and not host_done:
                            lines.append(f"{s[83]}: {host_hdr}")
                            host_done = True
                    if data is not None and not cl_done:
                        lines.append(f"{s[84]}: {len(data)}")
                    if not host_done:
                        lines.insert(1, f"{s[83]}: {host_hdr}")
                    sock.send(("\r\n".join(lines) + "\r\n\r\n").encode("utf-8"))
                    if data:
                        sock.send(data)
                    buf = [b""]

                    def line() -> bytes:
                        while b"\r\n" not in buf[0]:
                            buf[0] += sock.recv(4096)
                        ln, _, rest = buf[0].partition(b"\r\n")
                        buf[0] = rest
                        return ln

                    def readn(n: int) -> bytes:
                        while len(buf[0]) < n:
                            buf[0] += sock.recv(65536)
                        r = buf[0][:n]
                        buf[0] = buf[0][n:]
                        return r

                    status = int(line().split(b" ", 2)[1])
                    hdrs: dict[str, str] = {}
                    while True:
                        h = line()
                        if h == b"":
                            break
                        hk, _, hv = h.partition(b":")
                        hdrs[hk.decode("latin1").strip().lower()] = hv.decode("latin1").strip()
                    if "chunked" in hdrs.get(s[85], "").lower():
                        content = b""
                        while True:
                            size = int(line().split(b";")[0], 16)
                            if size == 0:
                                line()
                                break
                            content += readn(size)
                            readn(2)
                    elif s[84] in hdrs:
                        content = readn(int(hdrs[s[84]]))
                    else:
                        content = buf[0]
                        try:
                            while True:
                                content += sock.recv(65536)
                        except (ConnectionError, OSError):
                            pass
                        self._close_conn(key)

                    enc = hdrs.get(s[86], "").lower()
                    if "gzip" in enc:
                        content = gzip.decompress(content)
                    elif "deflate" in enc:
                        content = zlib.decompress(content)
                    if hdrs.get(s[87], "").lower() == "close":
                        self._close_conn(key)
                    else:
                        ka = hdrs.get("keep-alive")
                        if ka:
                            for part in ka.split(","):
                                pk, _, pv = part.strip().partition("=")
                                if pk.lower() == "timeout" and pv.strip().isdigit():
                                    sock.keep_alive = max(int(pv) - 2, 2)
                        sock.last_used = time.monotonic()
                    return status, content
                except (ConnectionError, OSError) as ex:
                    self._close_conn(key)
                    if isinstance(ex, TimeoutError):
                        raise
                    if fresh:
                        raise
        raise ConnectionError("request failed")

    def _close_conn(self, key: tuple[str, int]) -> None:
        sock = self._conns.pop(key, None)
        if sock is not None:
            try:
                sock.close()
            except Exception:
                pass

    def _api_call(
        self, url: str, params: dict[str, Any] | None = None, retry_count: int = 2, timeout: float | None = None
    ) -> Any:
        if isinstance(params, dict):
            params = self._signed(params)
        return self.request(
            f"{self.get_api_url()}/{url}",
            json.dumps(params, separators=(",", ":")) if params is not None else None,
            retry_count,
            timeout,
        )

    def get_api_url(self) -> str:
        assert self._strings is not None
        return f"https://{self._country}{self._strings[0]}:{self._strings[1]}"

    @staticmethod
    def _s(base: str, tag: str) -> str:
        return hashlib.md5(f"{base}{tag}".encode("utf-8")).hexdigest()

    def _base_headers(self, content_type: str) -> dict[str, str | None]:
        assert self._strings is not None and self._cid is not None and self._au is not None
        s = self._strings
        meta = f"{s[59]}{self._vid}"
        if self._mt:
            meta += (
                f"{s[71]}{self._s(self._username, 'c')[:8]}"
                f"{s[72]}{self._s(self._username, 'w')[:8]}"
                f"{s[73]}{self._vs}"
            )
        headers: dict[str, str | None] = {
            s[42].lower(): self._ua,
            s[58]: meta,
            s[88]: "gzip",
        }
        if self._region and self._lang and self._ccode:
            data = pad(f"{self._region}|{self._lang}|{self._ccode}".encode("utf-8"), 16)
            headers[s[60]] = base64.b64encode(AES.new(self._cid, AES.MODE_ECB).encrypt(data)).decode()
        headers[s[44]] = self._ti if self._ti else s[5]
        headers[s[43]] = "Basic " + self._au
        if self._account_type == "mova":
            headers[s[61]] = s[62]
        headers[s[45]] = content_type
        return headers

    def _refresh_expired_key(self) -> None:
        if self._key_expire:
            remaining = self._key_expire - time.time()
            if 0 < remaining <= 600:
                self.login()

    @staticmethod
    def _auth_failure(text: str) -> int:
        try:
            code = json.loads(text).get("code")
        except Exception:
            return 1
        return 1 if code is None or code == 401 else 2

    def _auth_headers(self, content_type: str) -> dict[str, str | None]:
        assert self._strings is not None
        headers = self._base_headers(content_type)
        if self._key:
            headers[self._strings[41]] = self._key
        return headers

    def _spliced(self, obj: dict[str, Any], top: bool) -> str:
        parts = []
        for k in sorted(obj.keys()):
            v = obj[k]
            if isinstance(v, dict):
                inner = self._spliced(v, False)
                parts.append(f"{k}=[{inner}]" if inner else f"{k}=]")
            elif isinstance(v, list):
                if top:
                    parts.append(f"{k}={json.dumps(v, sort_keys=True, separators=(',', ':'), ensure_ascii=False)}")
            elif isinstance(v, bool):
                parts.append(f"{k}={'true' if v else 'false'}")
            elif v is None:
                parts.append(f"{k}=null")
            elif top:
                parts.append(f"{k}={v}")
            else:
                parts.append(f"{k}={json.dumps(v, ensure_ascii=False)}")
        return "&".join(parts)

    def _signed(self, params: dict[str, Any]) -> dict[str, Any]:
        assert self._strings is not None and self._cid is not None
        ms = int(time.time() * 1000)
        base = self._spliced(params, True) + str(ms) + self._cid.decode("utf-8")
        result = dict(params)
        result[self._strings[63]] = hashlib.md5(base.encode("utf-8")).hexdigest()
        result[self._strings[64]] = ms
        return result

    @property
    def device_id(self) -> str | None:
        return self._did

    @property
    def logged_in(self) -> bool:
        return self._logged_in

    @property
    def auth_failed(self) -> bool:
        return self._auth_failed

    @property
    def connected(self) -> bool:
        return self._connected and self._client_connected

    @property
    def auth_key(self) -> str | None:
        return self._secondary_key

    def _reconnect_timer_cancel(self) -> None:
        if self._reconnect_timer is not None:
            self._reconnect_timer.cancel()

    def _reconnect_timer_task(self) -> None:
        self._reconnect_timer_cancel()
        if self._client_connecting and self._client_connected:
            self._client_connected = False
            _LOGGER.warning("MQTT client reconnect timed out")

    def _set_client_key(self) -> bool:
        if self._client is not None and self._client_key != self._key:
            self._client_key = self._key
            self._client.username_pw_set(self._uuid, self._client_key)
            return True
        return False

    def _client_task(self) -> None:
        while True:
            item = self._client_queue.get()
            if len(item) == 0:
                self._client_queue.task_done()
                self._client_thread = None
                return
            try:
                if item[1] is not None:
                    item[0](item[1])
                else:
                    item[0]()
            except Exception:
                _LOGGER.warning("MQTT client callback failed", exc_info=True)
            self._client_queue.task_done()

    @staticmethod
    def _on_client_connect(client: Client, self: DreameHomeCloudProtocol, flags: Any, rc: int) -> None:
        assert self._strings is not None
        self._client_connecting = False
        self._reconnect_timer_cancel()
        if rc == 0:
            self._client_established = True
            if not self._client_connected:
                self._client_connected = True
                _LOGGER.info("Connected to DreameHome MQTT broker")
            if self._country == "kr":
                client.subscribe(f"/{self._strings[6]}/{self._did}/{self._uid}/{self._model}/sg/")
            client.subscribe(f"/{self._strings[6]}/{self._did}/{self._uid}/{self._model}/{self._country}/")
            if self._connected_callback:
                self._client_queue.put((self._connected_callback, None))
        else:
            _LOGGER.warning("DreameHome MQTT connection failed: %s", rc)
            if not self._set_client_key():
                self._client_connected = False

    @staticmethod
    def _on_client_disconnect(client: Client, self: DreameHomeCloudProtocol, rc: int) -> None:
        if rc != 0 and not self._set_client_key():
            if rc == 5 and self._key_expire:
                if self.login():
                    self._set_client_key()
            if self._client_connected:
                if not self._client_connecting:
                    self._client_connecting = True
                    _LOGGER.info("DreameHome MQTT disconnected (%s), reconnecting...", rc)
                self._reconnect_timer_cancel()
                if self._reconnect_timer is None:
                    self._reconnect_timer = RestartableTimer()
                self._reconnect_timer.start(10, self._reconnect_timer_task)

    @staticmethod
    def _on_client_message(client: Client, self: DreameHomeCloudProtocol, message: Any) -> None:
        if not self._client_connected or not self._connected:
            self._client_connected = True
            self._connected = True
            if self._connected_callback:
                self._client_queue.put((self._connected_callback, None))

        if self._message_callback:
            try:
                response = json.loads(message.payload.decode("utf-8"))
                if "data" in response and response["data"]:
                    self._client_queue.put((self._message_callback, response["data"]))
            except Exception:
                _LOGGER.debug("Failed to decode MQTT message", exc_info=True)

    def _handle_device_info(self, info: dict[str, Any]) -> None:
        assert self._strings is not None
        self._uid = info.get(self._strings[7])
        self._did = str(info["did"])
        self._model = info.get(self._strings[30])
        self._host = info.get(self._strings[8])

    def login(self) -> bool:
        for k in list(self._conns):
            self._close_conn(k)

        if self._strings is None:
            self._strings = json.loads(zlib.decompress(base64.b64decode(DREAME_STRINGS), zlib.MAX_WBITS | 32))
            if self._account_type == "mova":
                self._strings[0] = self._strings[50]
                self._strings[3] = self._strings[51]
                self._strings[5] = f"{self._strings[5][:5]}2"
            elif self._account_type == "trouver":
                self._strings[0] = self._strings[52]
                self._strings[3] = self._strings[53]
                self._strings[5] = f"{self._strings[5][:5]}5"

        if self._account_type == "mova":
            self._cid = self._strings[56].encode("utf-8")
            self._vid = self._strings[66]
            self._au = self._strings[70]
            self._ua = self._strings[69]
            self._mt = True
        elif self._account_type == "trouver":
            self._cid = self._strings[57].encode("utf-8")
            self._vid = self._strings[67]
            self._au = self._strings[78]
            self._ua = self._strings[80]
            self._mt = False
        else:
            self._cid = self._strings[55].encode("utf-8")
            self._vid = self._strings[65]
            self._au = self._strings[4].split()[-1]
            self._ua = self._strings[79]
            self._mt = True

        self._auth_failed = False
        used_refresh_token = bool(self._secondary_key)
        try:
            s = self._strings
            if self._secondary_key:
                data = f"{s[77]}{self._secondary_key}"
            else:
                pw = hashlib.md5((self._password + s[2]).encode("utf-8")).hexdigest()
                data = f"{s[74]}{quote(self._username, safe='')}{s[11]}{pw}"
                if self._ccode and self._lang:
                    data = f"{data}{s[75]}{self._ccode}{s[76]}{self._lang}"

            headers = self._base_headers("application/x-www-form-urlencoded")
            status, content = self._http("POST", self.get_api_url() + self._strings[12], headers, data, 10)
            if status == 200:
                payload = json.loads(content)
                if self._strings[13] in payload:
                    self._key = payload.get(self._strings[13])
                    self._secondary_key = payload.get(self._strings[14])
                    self._key_expire = time.time() + payload.get(self._strings[15], 0)
                    self._uuid = payload.get("uid")
                    self._domain = payload.get("domain", self._domain)
                    self._region = payload.get("region", self._region)
                    self._lang = payload.get("lang", self._lang)
                    self._ccode = payload.get("country", self._ccode)
                    self._ti = payload.get(self._strings[17], self._ti)
                    self._logged_in = True
            elif status in (400, 401, 403):
                if used_refresh_token and self._username and self._password:
                    try:
                        err = json.loads(content)
                        if "error_description" in err and "refresh token" in err["error_description"]:
                            self._secondary_key = None
                            return self.login()
                    except Exception:
                        pass
                self._logged_in = False
                self._auth_failed = True
                _LOGGER.error("DreameHome login failed: %s", content.decode("utf-8", "replace"))
            else:
                self._logged_in = False
                _LOGGER.warning("DreameHome login failed (%s): %s", status, content.decode("utf-8", "replace"))
        except TimeoutError:
            self._logged_in = False
            _LOGGER.warning("DreameHome login timed out")
        except Exception as ex:
            self._logged_in = False
            _LOGGER.error("DreameHome login error: %s", ex)

        if self._logged_in:
            self._fail_count = 0
            self._connected = True
        return self._logged_in

    def get_devices(self) -> list[dict[str, Any]]:
        assert self._strings is not None
        response = self._api_call(f"{self._strings[18]}/{self._strings[19]}/{self._strings[22]}/{self._strings[23]}")
        if response and "data" in response and response.get("code") == 0:
            return list(response["data"].get("page", {}).get("records", []))
        return []

    def get_device_info(self) -> dict[str, Any] | None:
        assert self._strings is not None
        if not self._did:
            return None
        response = self._api_call(
            f"{self._strings[18]}/{self._strings[19]}/{self._strings[22]}/{self._strings[24]}",
            {"did": self._did},
        )
        if response and "data" in response and response.get("code") == 0:
            data = response["data"]
            self._handle_device_info(data)
            otc = self._api_call(
                f"{self._strings[18]}/{self._strings[20]}/{self._strings[25]}",
                {"did": self._did},
            )
            if otc and "data" in otc and otc.get("code") == 0 and self._strings[26] in otc["data"]:
                data = {**otc["data"][self._strings[26]][self._strings[27]], **data}
            return data
        return None

    def connect(
        self,
        message_callback: Callable[[dict[str, Any]], None] | None = None,
        connected_callback: Callable[[], None] | None = None,
    ) -> dict[str, Any] | None:
        assert self._strings is not None
        if not self._logged_in:
            return None
        info = self.get_device_info()
        if not info:
            return None
        if message_callback:
            self._message_callback = message_callback
            self._connected_callback = connected_callback
            if self._client is None and self._host:
                if self._client_thread is None:
                    self._client_thread = Thread(target=self._client_task, daemon=True)
                    self._client_thread.start()
                try:
                    host = self._host.split(":")
                    if self._country == "kr":
                        host[0] = host[0].replace("10100", "10000")
                    key = f"{self._strings[47]}{self._s(str(self._did), self._strings[90] + self._vs)}"
                    if paho.mqtt.__version__[0] > "1":
                        self._client = _DreameMQTTClient(
                            paho.mqtt.client.CallbackAPIVersion.VERSION1,
                            key,
                            clean_session=True,
                            userdata=self,
                        )
                    else:
                        self._client = _DreameMQTTClient(
                            key,
                            clean_session=True,
                            userdata=self,
                        )
                    self._client.on_connect = DreameHomeCloudProtocol._on_client_connect
                    self._client.on_disconnect = DreameHomeCloudProtocol._on_client_disconnect
                    self._client.on_message = DreameHomeCloudProtocol._on_client_message
                    self._client.reconnect_delay_set(1, 15)
                    self._client_key = None
                    self._set_client_key()
                    self._client.connect_timeout = 10
                    self._client.disable_logger()
                    self._client_connecting = True
                    self._client.connect(host[0], port=int(host[1]), keepalive=60)
                    self._client.loop_start()
                except Exception as ex:
                    self._client_connecting = False
                    _LOGGER.error("Connecting to DreameHome MQTT client failed: %s", ex)
                    if self._client_established:
                        self._client = None
            elif not self._client_connected and not self._client_connecting:
                self._set_client_key()
                try:
                    self._client_connecting = True
                    self._client.reconnect()
                except Exception as ex:
                    self._client_connecting = False
                    _LOGGER.debug("MQTT reconnect failed, resetting client: %s", ex)
                    self._client = None
        self._connected = True
        return info

    def send(self, method: str, parameters: Any, retry_count: int = 2, timeout: float | None = None) -> Any:
        assert self._strings is not None
        host = ""
        if self._host:
            host = f"-{self._host.split('.')[0]}"

        self._id += 1
        api_response = self._api_call(
            f"{self._strings[32]}{host}/{self._strings[22]}/{self._strings[33]}",
            {
                "did": str(self._did),
                "id": self._id,
                "data": {
                    "did": str(self._did),
                    "id": self._id,
                    "method": method,
                    "params": parameters,
                },
            },
            retry_count,
            timeout,
        )
        if (
            api_response is None
            or "data" not in api_response
            or api_response["data"] is None
            or "result" not in api_response["data"]
        ):
            if api_response and api_response.get("success") is True and retry_count > 0:
                return self.send(method, parameters, 0, timeout)
            if api_response:
                _LOGGER.warning("Failed to execute RPC %s: %s", method, api_response)
            return None
        return api_response["data"]["result"]

    def get_properties(self, properties: list[tuple[int, int]], chunk_size: int = 12) -> dict[tuple[int, int], Any]:
        """Fetch MIoT properties via RPC in chunks."""
        if not self._did:
            return {}
        results: dict[tuple[int, int], Any] = {}
        for i in range(0, len(properties), chunk_size):
            batch = [{"did": str(self._did), "siid": s, "piid": p} for s, p in properties[i : i + chunk_size]]
            res = self.send("get_properties", batch)
            if isinstance(res, list):
                for item in res:
                    if item.get("code") == 0:
                        results[(item["siid"], item["piid"])] = item.get("value")
        return results

    def set_properties(self, items: list[tuple[int, int, Any]]) -> list[dict[str, Any]] | None:
        """Set one or more MIoT properties via RPC."""
        if not self._did:
            return None
        payload = [{"did": str(self._did), "siid": s, "piid": p, "value": v} for s, p, v in items]
        res = self.send("set_properties", payload)
        return res if isinstance(res, list) else None

    def set_property(self, siid: int, piid: int, value: Any) -> bool:
        """Set a single MIoT property and return True if the device acknowledged code 0."""
        res = self.set_properties([(siid, piid, value)])
        if not res:
            return False
        return all(item.get("code") == 0 for item in res)

    def request(
        self, url: str, data: str | None, retry_count: int = 2, timeout: float | None = None, retried: bool = False
    ) -> Any:
        assert self._strings is not None
        if not timeout:
            timeout = 6
        self._refresh_expired_key()
        retries = 0
        retry_count = max(0, retry_count)
        result = None
        while retries < retry_count + 1:
            if retries:
                sleep(min(0.5 * 2 ** (retries - 1), 2))
            result = None
            try:
                headers = self._auth_headers(self._strings[46])
                result = self._http("POST", url, headers, data, timeout)
            except TimeoutError:
                retries += 1
                if self._connected:
                    _LOGGER.warning("DreameHome request timed out (timeout=%s)", timeout)
                continue
            except Exception as ex:
                retries += 1
                if self._connected:
                    _LOGGER.warning("DreameHome request error: %s", ex)
                continue

            if result[0] in (429, 502, 503, 504) and retries < retry_count:
                retries += 1
                continue
            break

        if result is not None:
            status, content = result
            if status == 200:
                try:
                    response = json.loads(content)
                except ValueError:
                    _LOGGER.warning("Invalid JSON response from DreameHome: %s", content[:200])
                else:
                    self._fail_count = 0
                    self._connected = True
                    return response
            elif status == 401:
                if self._auth_failure(content.decode("utf-8", "replace")) == 2:
                    self._logged_in = False
                    self._auth_failed = True
                    _LOGGER.error("DreameHome session invalid")
                elif not retried and self.login():
                    return self.request(url, data, retry_count, timeout, True)
            else:
                _LOGGER.warning("DreameHome API call failed (%s): %s", status, content.decode("utf-8", "replace"))

        if self._fail_count >= 5:
            self._connected = False
        else:
            self._fail_count += 1
        return None

    def disconnect(self) -> None:
        for k in list(self._conns):
            self._close_conn(k)
        self._connected = False
        self._logged_in = False
        self._auth_failed = False
        if self._reconnect_timer is not None:
            self._reconnect_timer.stop()
        if self._client is not None:
            try:
                self._client.disconnect()
                self._client.loop_stop()
            except Exception:
                pass
            self._client = None
            self._client_connected = False
            self._client_connecting = False
        if self._client_thread is not None:
            self._client_queue.put(())
        self._message_callback = None
        self._connected_callback = None
