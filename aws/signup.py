import base64
import hashlib
import json
import os
import re
import secrets
import time
from urllib.parse import parse_qs

import boto3
from botocore.exceptions import ClientError

table = boto3.resource('dynamodb').Table(os.environ['TABLE'])
ses = boto3.client('sesv2')
url = ''
notice = 'Email me Harpoon Studios game news and playtest invitations.'


def response(message, status=200):
    return {'statusCode': status, 'body': message, 'headers': {
        'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store',
        'Referrer-Policy': 'no-referrer', 'Content-Security-Policy': "default-src 'none'; form-action 'self'; frame-ancestors 'none'"
    }}


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def subscribe(email, now):
    if len(email) > 254 or not re.fullmatch(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,63}', email):
        return response('Enter a valid email address.', 400)
    key = {'id': digest(email.lower())}
    token = secrets.token_urlsafe(32)
    pending = {**key, 'email': email, 'state': 'pending', 'token': digest(token),
               'expires': now + 86400, 'requested': now, 'notice': notice}
    try:
        table.put_item(Item=pending, ConditionExpression='attribute_not_exists(id) OR expires <= :now',
                       ExpressionAttributeValues={':now': now})
    except table.meta.client.exceptions.ConditionalCheckFailedException:
        return response('Check your inbox for a confirmation link if needed.')
    try:
        table.update_item(Key={'id': f'quota-{now // 86400}'},
                          UpdateExpression='SET expires = :expiry ADD sends :one',
                          ConditionExpression='attribute_not_exists(sends) OR sends < :limit',
                          ExpressionAttributeValues={':one': 1, ':limit': 100, ':expiry': now + 172800})
        ses.send_email(FromEmailAddress=os.environ['SENDER'], Destination={'ToAddresses': [email]},
                       Content={'Simple': {'Subject': {'Data': 'Confirm your Harpoon Studios signup'},
                                          'Body': {'Text': {'Data': f'{notice}\nConfirm within 24 hours:\n{url}/confirm?id={key["id"]}&token={token}\nIf you did not request this, ignore this email.'}}}})
    except ClientError:
        table.delete_item(Key=key, ConditionExpression='#token = :token AND #s = :pending',
                          ExpressionAttributeNames={'#s': 'state', '#token': 'token'},
                          ExpressionAttributeValues={':token': digest(token), ':pending': 'pending'})
        return response('Please try again later.', 503)
    return response('Check your inbox for a confirmation link if needed.')


def handler(event, context):
    global url
    url = 'https://' + event['requestContext']['domainName'] + '/live'
    now = int(time.time())
    method = event['requestContext']['http']['method']
    action = event['rawPath'].split('/')[-1]
    body = event.get('body') or ''
    if len(body) > 2048:
        return response('Invalid request.', 400)
    if event.get('isBase64Encoded'):
        try:
            body = base64.b64decode(body, validate=True).decode('utf-8')
        except ValueError:
            return response('Invalid request.', 400)
    if action == 'subscribe' and method == 'POST':
        try:
            email = json.loads(body)['email'].strip()
        except (ValueError, KeyError, TypeError, AttributeError):
            return response('Enter a valid email address.', 400)
        return subscribe(email, now)
    if action not in ('confirm', 'unsubscribe') or method not in ('GET', 'POST'):
        return response('Not found.', 404)
    params = event.get('queryStringParameters') or {}
    if method == 'POST':
        params = {k: v[0] for k, v in parse_qs(body).items()}
    identifier, token = params.get('id', ''), params.get('token', '')
    if not re.fullmatch('[a-f0-9]{64}', identifier) or not re.fullmatch('[A-Za-z0-9_-]{43}', token):
        return response('Invalid link.', 400)
    if method == 'GET':
        label = 'Confirm signup' if action == 'confirm' else 'Unsubscribe'
        return response(f'<form method="post"><input type="hidden" name="id" value="{identifier}"><input type="hidden" name="token" value="{token}"><button>{label}</button></form>')
    values = {':token': digest(token), ':now': now}
    names = {'#s': 'state'}
    if action == 'confirm':
        names['#token'] = 'token'
        condition = '#token = :token AND #s = :old AND expires > :now'
        update = 'SET #s = :new, confirmed = :now, optout = :optout REMOVE expires, #token'
        values.update({':old': 'pending', ':new': 'active', ':optout': secrets.token_urlsafe(32)})
    else:
        condition = 'optout = :token AND #s = :old'
        values[':token'] = token
        update = 'SET #s = :new, unsubscribed = :now, expires = :expiry REMOVE email, optout'
        values.update({':old': 'active', ':new': 'unsubscribed', ':expiry': now + 86400})
    try:
        table.update_item(Key={'id': identifier}, ConditionExpression=condition, UpdateExpression=update,
                          ExpressionAttributeNames=names, ExpressionAttributeValues=values)
    except table.meta.client.exceptions.ConditionalCheckFailedException:
        return response('This link has expired or already been used.', 409)
    return response('Welcome aboard!' if action == 'confirm' else 'You have unsubscribed.')
