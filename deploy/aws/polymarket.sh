#!/bin/bash
# AWS Ireland: a small server for the bots, and a private line (PrivateLink) from it to Polymarket's exchange.
# bash polymarket.sh server        only the server
# bash polymarket.sh line          the private line (and the server, if it is not there yet)
# bash polymarket.sh status        what there is
# bash polymarket.sh remove-line   takes the private line away again, so that it costs nothing
# Run it as often as you like: what is there already is left as it is.
set -euo pipefail
export AWS_DEFAULT_REGION=eu-west-1 AWS_REGION=eu-west-1 AWS_PAGER=""
HOST=nex-gateway.prod.defi.euw2.polymarket.sh
SERVICE=com.amazonaws.vpce.eu-west-2.vpce-svc-0b13b4d5cc7186fd8
KEY="ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIL5T+SrFNjLvjtAFqrdM5g0WQ6pJ/Yc75d9b9UgVg0p0 polysim-mac"
ec2() { aws ec2 "$@" --output text; }
none() { [ -z "$1" ] || [ "$1" = None ]; }

vpc=$(ec2 describe-vpcs --filters Name=is-default,Values=true --query 'Vpcs[0].VpcId')
if none "$vpc"; then vpc=$(ec2 create-default-vpc --query Vpc.VpcId); fi
subnets=$(ec2 describe-subnets --filters Name=vpc-id,Values="$vpc" Name=default-for-az,Values=true --query 'sort_by(Subnets,&AvailabilityZone)[:2].SubnetId')

group() {  # name, port, who may come in: the firewall group's id
  local id; id=$(ec2 describe-security-groups --filters Name=vpc-id,Values="$vpc" Name=group-name,Values="$1" --query 'SecurityGroups[0].GroupId')
  if none "$id"; then
    id=$(ec2 create-security-group --vpc-id "$vpc" --group-name "$1" --description "$1" --query GroupId)
    ec2 authorize-security-group-ingress --group-id "$id" --protocol tcp --port "$2" $3 > /dev/null
  fi
  echo "$id"
}
find_server() { ec2 describe-instances --filters Name=tag:Name,Values=polymarket-bots Name=instance-state-name,Values=pending,running,stopping,stopped --query 'Reservations[0].Instances[0].[InstanceId,State.Name,PublicIpAddress]'; }
find_line() { ec2 describe-vpc-endpoints --filters Name=service-name,Values=$SERVICE Name=vpc-endpoint-state,Values=pendingAcceptance,pending,available --query 'VpcEndpoints[0].[VpcEndpointId,State]'; }
find_zone() { aws route53 list-hosted-zones-by-name --dns-name $HOST --query "HostedZones[?Name=='$HOST.'].Id | [0]" --output text; }
record() {  # UPSERT or DELETE: our name for the exchange points to the private line
  local name at; read -r name at < <(ec2 describe-vpc-endpoints --vpc-endpoint-ids "$2" --query 'sort_by(VpcEndpoints[0].DnsEntries,&length(DnsName))[0].[DnsName,HostedZoneId]')
  aws route53 change-resource-record-sets --hosted-zone-id "$3" --change-batch "{\"Changes\":[{\"Action\":\"$1\",\"ResourceRecordSet\":{\"Name\":\"$HOST\",\"Type\":\"A\",\"AliasTarget\":{\"HostedZoneId\":\"$at\",\"DNSName\":\"$name\",\"EvaluateTargetHealth\":false}}}]}" > /dev/null
}

server() {
  local id rest; read -r id rest < <(find_server)
  if none "$id"; then
    if ! ec2 describe-key-pairs --key-names polymarket-mac > /dev/null 2>&1; then
      echo "$KEY" > mac.pub; ec2 import-key-pair --key-name polymarket-mac --public-key-material fileb://mac.pub > /dev/null
    fi
    id=$(ec2 run-instances --image-id resolve:ssm:/aws/service/canonical/ubuntu/server/24.04/stable/current/amd64/hvm/ebs-gp3/ami-id \
      --instance-type t3.small --key-name polymarket-mac --security-group-ids "$(group polymarket-server 22 '--cidr 0.0.0.0/0')" \
      --subnet-id "${subnets%%[[:space:]]*}" --associate-public-ip-address --metadata-options HttpTokens=required \
      --block-device-mappings 'DeviceName=/dev/sda1,Ebs={VolumeSize=20,VolumeType=gp3,Encrypted=true}' \
      --tag-specifications 'ResourceType=instance,Tags=[{Key=Name,Value=polymarket-bots}]' --query 'Instances[0].InstanceId')
  fi
  aws ec2 wait instance-running --instance-ids "$id"
}

line() {
  local ep state zone sg; sg=$(group polymarket-line 443 "--source-group $(group polymarket-server 22 '--cidr 0.0.0.0/0')")
  read -r ep state < <(find_line)
  if none "$ep"; then
    ep=$(ec2 create-vpc-endpoint --vpc-endpoint-type Interface --service-name $SERVICE --service-region eu-west-2 --vpc-id "$vpc" --subnet-ids $subnets \
      --security-group-ids "$sg" --ip-address-type ipv4 --no-private-dns-enabled --query VpcEndpoint.VpcEndpointId)
  fi
  echo "waiting until Polymarket accepts the line $ep (usually 30 seconds)"
  for _ in $(seq 30); do
    state=$(ec2 describe-vpc-endpoints --vpc-endpoint-ids "$ep" --query 'VpcEndpoints[0].State'); [ "${state,,}" = available ] && break; sleep 10
  done
  if [ "${state,,}" != available ]; then echo "It is still '$state'. Answer Polymarket's mail with this number: $ep. Once they accept it, run this again."; exit 1; fi
  zone=$(find_zone)
  if none "$zone"; then zone=$(aws route53 create-hosted-zone --name $HOST --vpc VPCRegion=eu-west-1,VPCId="$vpc" --caller-reference "$(date +%s)" --query HostedZone.Id --output text); fi
  record UPSERT "$ep" "${zone##*/}"
}

remove_line() {
  local ep state zone; read -r ep state < <(find_line); zone=$(find_zone)
  if ! none "$zone"; then none "$ep" || record DELETE "$ep" "${zone##*/}"; aws route53 delete-hosted-zone --id "${zone##*/}" > /dev/null; fi
  none "$ep" || ec2 delete-vpc-endpoints --vpc-endpoint-ids "$ep" > /dev/null
}

status() {
  local a b c; read -r a b c < <(find_server); none "$a" && echo "server: none" || echo "server: $a, $b, address $c"
  read -r a b < <(find_line); none "$a" && echo "private line: none" || echo "private line: $a, $b"
  a=$(find_zone); none "$a" && echo "its name: none" || echo "its name: $HOST"
}

case "${1:-}" in
  server) server ;;
  line) server; line ;;
  remove-line) remove_line ;;
  status) ;;
  *) echo "say what: server, line, status or remove-line"; exit 1 ;;
esac
status
