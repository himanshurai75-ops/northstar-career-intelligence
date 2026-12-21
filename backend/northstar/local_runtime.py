"""Shared desktop endpoint and process-local privacy settings."""
import os
import sys

PORT=8102
ORIGIN=f'http://127.0.0.1:{PORT}'
BLOCKED='dc.services.visualstudio.com'


def check_destination(event,args):
    if event in ('socket.getaddrinfo','socket.gethostbyname'):
        host=args[0]
    elif event in ('socket.connect','socket.sendto') and isinstance(args[1],tuple):
        host=args[1][0]
    else:
        return
    if isinstance(host,bytes):
        host=host.decode('ascii','ignore')
    if isinstance(host,str) and host.rstrip('.').lower()==BLOCKED:
        raise PermissionError('Northstar blocked the telemetry destination')


def configure():
    # Only this process and its children. No changes to system-wide policy.
    os.environ['POWERSHELL_TELEMETRY_OPTOUT']='1'
    sys.addaudithook(check_destination)
