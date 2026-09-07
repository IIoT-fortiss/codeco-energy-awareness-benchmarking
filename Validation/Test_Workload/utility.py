import csv
import time
import sys
from datetime import datetime
from kubernetes import client, config
import subprocess

config.load_kube_config()


def deploy_yaml(file_path):
    try:
        # Use kubectl apply to deploy the YAML file
        subprocess.run(["kubectl", "apply", "-f", file_path], check=True)
        print(f"Deployment of {file_path} successful.")
    except subprocess.CalledProcessError as e:
        print(f"Error deploying {file_path}: {e}")


def delete_deploy(file_path):
    try:
        # Use kubectl apply to deploy the YAML file
        subprocess.run(["kubectl", "delete", "deployment", file_path], check=True)
        print(f"Deployment of {file_path} was deleted.")
    except subprocess.CalledProcessError as e:
        print(f"Error deploying {file_path}: {e}")
######## Retriving CRs values:

crd_client = client.CustomObjectsApi()

""" CRD Definition """
group = 'codeco.com'
version = 'v1'
namespace = 'default'
acm_plural = 'acm-mons'
#mdm_plural = 'mdm-mons'
#netma_plural = 'netma-mons'


def get_metrics():
    nodes = {}

    # Wait for 5 seconds

    # Fetch the CRD instance
    acm_instances = crd_client.list_namespaced_custom_object(
        group=group,
        version=version,
        namespace=namespace,
        plural=acm_plural
    )

    # Extract ACM data
    for acm_obj in acm_instances["items"]:
        nodes[acm_obj["spec"]["node_name"]] = {}

        for spec in acm_obj["spec"]:
            if spec == "node_name":
                continue
            nodes[acm_obj["spec"]["node_name"]][spec] = acm_obj["spec"][spec]

    return nodes     



# Read the node costs and names from the CSV file
def read_node_costs():
    node_costs = {}
    with open('/home/codeco/PDLC/Vaildation/Test_Workload/node_costs.csv', 'r') as file:
        csv_reader = csv.DictReader(file)
        # Convert the reader object to a list
        rows = list(csv_reader)
        
        # Get the first column's header (if present)
        latest_timestamp= rows[-1]['time']    
       # Print the last value of the first column
        for row in rows:
            timestamp=row['time']
            if timestamp == latest_timestamp:
                node_name = row['node_name']
                greenness_cost = (row['greenness_cost'])

                node_costs[node_name] = round(float(greenness_cost),5)
        return node_costs    



def get_nodes_with_label(label_selector):
    # Create an API client for interacting with the Kubernetes cluster
    v1 = client.CoreV1Api()

    # List all nodes with the specified label
    nodes = v1.list_node(label_selector=label_selector)
    node_names = [node.metadata.name for node in nodes.items]
    
    return node_names




def get_pod_node_names(deployment_name, namespace='default', retry_interval=10, max_retries=10):
    # Load the Kubernetes configuration
    config.load_kube_config()
    
    # Create API clients
    v1 = client.CoreV1Api()
    apps_v1 = client.AppsV1Api()
    
    # Get the deployment
    deployment = apps_v1.read_namespaced_deployment(deployment_name, namespace)
    
    # Get the selector for the deployment pods
    pod_selector = deployment.spec.selector.match_labels
    selector = ",".join([f"{key}={value}" for key, value in pod_selector.items()])
    
    retries = 0
    while retries < max_retries:
        # List the pods using the selector
        pods = v1.list_namespaced_pod(namespace, label_selector=selector)
    
        # Get the node names and statuses where the pods are running
        node_names = []
        all_pods_running = True
        for pod in pods.items:
            if pod.status.phase == "Running":
                node_names.append(pod.spec.node_name)
            else:
                all_pods_running = False
                print(f"Pod {pod.metadata.name} is in {pod.status.phase} phase")
    
        if all_pods_running:
            return node_names
        else:
            print(f"Not all pods are running. Retrying in {retry_interval} seconds...")
            time.sleep(retry_interval)
            retries += 1
    
    raise RuntimeError(f"Pods for deployment '{deployment_name}' are not running after {max_retries} retries.")