"""Deploy the existing Harpoon stack and its manual Amplify branch."""
import json
import subprocess
import tempfile
import textwrap
import time
import zipfile
from pathlib import Path

APP = 'd2nyl5y946jnco'
BRANCH = 'preview'
FILES = ['index.html', 'scene.js', 'waves.js', 'dialogue.js', 'island.glb', 'pescha.glb']


def aws(*args):
    return subprocess.check_output(['aws', *args, '--no-cli-pager'], text=True)


def amplify(action, *args):
    return json.loads(aws('amplify', action, '--app-id', APP, '--branch-name', BRANCH, *args))


def deploy():
    for script in FILES:
        if script.endswith('.js'):
            subprocess.run(['node', '--check', script], check=True)
    code = Path('aws/signup.py').read_text()
    compile(code, 'signup.py', 'exec')
    template = Path('aws/template.yaml').read_text()
    template = template.replace('CodeUri: .', 'InlineCode: |\n' + textwrap.indent(code, '        '))
    template = template.replace('signup.handler', 'index.handler')
    with tempfile.TemporaryDirectory() as directory:
        stack = Path(directory, 'stack.yaml')
        stack.write_text(template)
        archive = Path(directory, 'site.zip')
        with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as site:
            for file in FILES:
                site.write(file)
        print(aws('cloudformation', 'deploy', '--stack-name', 'Harpoon', '--template-file', str(stack),
                  '--capabilities', 'CAPABILITY_IAM', '--tags', 'Project=Harpoon', '--no-fail-on-empty-changeset'))
        job = amplify('create-deployment')
        try:
            subprocess.run(['curl', '-fsS', '-T', str(archive), job['zipUploadUrl']], check=True)
            amplify('start-deployment', '--job-id', job['jobId'])
        except Exception:
            amplify('stop-job', '--job-id', job['jobId'])
            raise
        for _ in range(90):
            state = amplify('get-job', '--job-id', job['jobId'])['job']['summary']['status']
            if state == 'SUCCEED':
                print('Amplify deployment complete')
                return
            if state in ('FAILED', 'CANCELLED'):
                raise RuntimeError(state)
            time.sleep(5)
        raise TimeoutError('Amplify deployment still pending')


if __name__ == '__main__':
    deploy()
